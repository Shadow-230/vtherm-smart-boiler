"""W61, the opening time of a relay's actuator, at control's level in Home Assistant: the longer of
VT's activation delay (at most 5 minutes of it) and the field
(``research/2026-12-31-plan-w61/fixes-8-opening-time.md``, the owner's choice 1b), on both ways of
driving the boiler, a gateway ("water") and a relay.

Written from the decision, not from the code. What is asserted is what the boiler is written: no
start before the time that counts, a start after it — never held for ever —, with VT's helper on
all along (as where the plugin's "no" did not reach VT) and where VT announces its own delay.
"""

# The control tests' ``rig`` and ``relay`` fixtures are imported by name.
# ruff: noqa: F811

from __future__ import annotations

import math
from typing import Any

import pytest

from .guard_support import issue
from .test_control import (  # the fixtures come with them
    VT_DELAY,
    FakeRelay,
    Rig,
    relay,  # noqa: F401
    rig,  # noqa: F401
    vt_waits,
)
from .valve_guard_house import (
    MINUTE,
    OPENING,
    PATHS,
    asking,
    open_house,
    relay_room,
    relay_says,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

both_paths = pytest.mark.parametrize("path", PATHS)


def _id(value: object) -> str:
    return f"{type(value).__name__}-{str(value)[:10]}"


def told(rig: Rig, delay: Any) -> None:
    """VT tells its delay as ``delay`` now (``None``: it tells none)."""
    if delay is None:
        rig.zones.stand_in.entry_infos.pop(VT_DELAY, None)
    else:
        rig.zones.stand_in.entry_infos[VT_DELAY] = delay


async def opening_relay(rig: Rig, relay: FakeRelay, path: str, *, field: Any, delay: Any):
    """A relay room that is off, the guard on with ``field`` as its opening time and VT's delay
    ``delay``; a minute on, then the relay is switched on and the room asks, VT's helper on."""
    device = relay_room(rig, "living", "off", asks=False)
    told(rig, delay)
    house = await open_house(rig, path, relay, opening=field)
    await house.run(MINUTE)
    relay_says(rig, device, "on")
    asking(rig, "living")
    rig.zones.set_helper("on")
    assert not house.lit()
    return house


@both_paths
@pytest.mark.parametrize(
    ("delay", "field", "expected"),
    [(60, 3, 180), (240, 3, 240), (0, 0, 0), (120, 0, 120), (600, 3, 300), (600, 8, 480)],
)
async def test_no_start_before_the_time_that_counts_and_one_after_it(
    rig: Rig, relay: FakeRelay, path: str, delay: int, field: int, expected: int
) -> None:
    house = await opening_relay(rig, relay, path, field=field, delay=delay)
    mark = house.mark()
    if expected:
        steps = await house.run(expected - 10)
        assert not house.lit(mark), (delay, field)
        assert all(OPENING in step.reasons for step in steps)
    start = await house.heats_within(40)
    assert start is not None, "held for ever"
    assert start <= 20


@both_paths
async def test_vts_short_delay_does_not_shorten_the_field(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """VT's delay of 60 s beside the field at 3 minutes: the 3 minutes count, also once VT's
    helper has been on for a long time."""
    house = await opening_relay(rig, relay, path, field=3, delay=60)
    mark = house.mark()
    await house.run(170)
    assert not house.lit(mark)
    assert house.told("may_start") is False
    await house.run(20)
    assert house.heats()


@both_paths
async def test_vts_delay_and_the_field_run_together_never_at_their_sum(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """R12: VT announces its delay of 4 minutes as the relay comes on, the field is 3 minutes: the
    opening time is 4, VT's own wait is 4, so the start comes at 4 minutes, not at 7 or 8."""
    device = relay_room(rig, "living", "off", asks=False)
    told(rig, 240)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    rig.zones.set_helper("off")
    relay_says(rig, device, "on")
    asking(rig, "living")
    await vt_waits(rig, 240)
    await house.run(230)
    assert not house.lit()
    rig.zones.set_helper("on")  # VT's delay is over
    await house.run(20)
    assert house.heats()


@both_paths
async def test_the_later_of_the_field_and_vts_own_wait_starts_the_heat(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """VT's delay of 1 minute is over long before the field's 3: the helper on at 1 minute starts
    nothing; the start comes once the relay has been on 3 minutes."""
    device = relay_room(rig, "living", "off", asks=False)
    told(rig, 60)
    house = await open_house(rig, path, relay)
    await house.run(MINUTE)
    rig.zones.set_helper("off")
    relay_says(rig, device, "on")
    asking(rig, "living")
    await vt_waits(rig, 60)
    await house.run(70)
    rig.zones.set_helper("on")  # VT's delay is over after a minute
    await house.run(100)
    assert not house.lit()
    await house.run(20)
    assert house.heats()


# --- VT's delay changes, or is no longer told, while a relay opens ---------------------------


@both_paths
async def test_vts_delay_no_longer_told_while_a_relay_opens_leaves_the_field(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """VT's delay of 4 minutes, then none told after a minute: the field's 3 minutes count — no
    start before them, and heat comes, not held for ever."""
    house = await opening_relay(rig, relay, path, field=3, delay=240)
    mark = house.mark()
    await house.run(60)
    told(rig, None)
    await house.run(100)  # the relay has been on 160 s of the 180 now needed
    assert not house.lit(mark)
    start = await house.heats_within(60)
    assert start is not None
    assert start <= 30


@both_paths
async def test_vts_delay_changed_to_a_longer_one_while_a_relay_opens_counts_at_once(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    house = await opening_relay(rig, relay, path, field=3, delay=60)
    mark = house.mark()
    await house.run(100)
    told(rig, 300)  # the relay has been on 100 s of the 300 now needed
    await house.run(190)
    assert not house.lit(mark)
    start = await house.heats_within(40)
    assert start is not None
    assert start <= 20


@both_paths
async def test_vts_delay_changed_to_a_shorter_one_never_starts_before_the_field(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    house = await opening_relay(rig, relay, path, field=3, delay=300)
    mark = house.mark()
    await house.run(60)
    told(rig, 30)  # shorter than the field: the field's 3 minutes count
    await house.run(110)
    assert not house.lit(mark)
    start = await house.heats_within(40)
    assert start is not None
    assert start <= 20


@both_paths
async def test_with_the_field_at_zero_a_vt_delay_no_longer_told_leaves_a_relay_open_at_once(
    rig: Rig, relay: FakeRelay, path: str
) -> None:
    """Neither side left: a relay that is on is open, no hold for ever."""
    house = await opening_relay(rig, relay, path, field=0, delay=300)
    await house.run(60)
    assert not house.lit()
    told(rig, None)
    start = await house.heats_within(40)
    assert start is not None
    assert start <= 20


# --- wrong input from VT, or in the stored field --------------------------------------------

WRONG_DELAYS = ["soon", "", "180", True, False, [], math.nan, math.inf, -math.inf, -5, 10**400]


@both_paths
@pytest.mark.parametrize("delay", WRONG_DELAYS, ids=_id)
async def test_a_vt_delay_that_is_wrong_leaves_the_field_and_heat_comes(
    rig: Rig, relay: FakeRelay, path: str, delay: Any
) -> None:
    """Wrong type or range from VT: no crash (no step fails), no start before the field's 3
    minutes, and the start comes after — never held for ever, never at once."""
    house = await opening_relay(rig, relay, path, field=3, delay=delay)
    mark = house.mark()
    await house.run(170)
    assert not house.lit(mark)
    start = await house.heats_within(150)  # a huge number may read as 5 minutes at most
    assert start is not None, "held for ever"


@both_paths
@pytest.mark.parametrize(("delay", "expected"), [(0, 180), (240, 240), (60, 180)])
async def test_a_field_not_stored_counts_as_three_minutes_with_vts_delay_where_longer(
    rig: Rig, relay: FakeRelay, path: str, delay: int, expected: int
) -> None:
    """A stored guard with no opening time (``None``, usable): the default of 3 minutes stands in
    its place, and VT's delay counts where it is longer."""
    house = await opening_relay(rig, relay, path, field=None, delay=delay)
    mark = house.mark()
    await house.run(expected - 10)
    assert not house.lit(mark)
    start = await house.heats_within(40)
    assert start is not None
    assert start <= 20


@both_paths
@pytest.mark.parametrize("field", ["", "3", True, math.nan, math.inf, -1, 11], ids=_id)
async def test_a_stored_field_that_cannot_be_used_switches_the_guard_off_whatever_vt_says(
    rig: Rig, relay: FakeRelay, path: str, field: Any
) -> None:
    """A stored field out of range or of the wrong kind: the whole guard is off with its repair
    issue (as for any unusable stored number), so VT's long delay holds nothing on its own
    account: control runs and the heat is not held for ever."""
    house = await opening_relay(rig, relay, path, field=field, delay=300)
    assert issue(rig) is not None, repr(field)
    start = await house.heats_within(60)
    assert start is not None, repr(field)
