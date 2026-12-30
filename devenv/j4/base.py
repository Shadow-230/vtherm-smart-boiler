"""J4: an instance's options walked back to a base (``options.py``) — instance 1's gateway base,
or the starts criterion's house on instances 2 to 5 (docs/en/testing/test-environment.md §5), the comfort correction
on where a run compares it (K4: F8; refused while the correction is not offered, I22). Refused
while control is on: a change of how the hand-back is made waits until none is owed — switch
control off first, and let the hand-back finish.

``mixing`` (J4 on qas 284af33, 2026-12-11: a host stopped in MV7 left the floor fixed, and every
MV scenario was rightly refused): the floor's circuit on the stand-alone and the entity instances
put back to the base the runner expects (``run.MIXING_BASE``) — its form as MV7's ``finally``
answers it (back to its curve, its highest water, the limiter), its curve's slope and shift as
the Boiler page saves them (I28.9).

Usage: HA_INSTANCE=N scripts/env.sh python devenv/j4/base.py gateway|starts [--correction]
       HA_INSTANCE=N scripts/env.sh python devenv/j4/base.py mixing
"""

from __future__ import annotations

import asyncio
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import HA, ROLE_ENTITY
from options import (
    BASE_GATEWAY,
    BASE_STARTS,
    CORRECTION_NOT_OFFERED,
    CORRECTION_OFFERED,
    GATEWAY_ITEMS,
)
from walk import page_view, save_options

BASES = {"gateway": BASE_GATEWAY, "starts": BASE_STARTS}
PAGE_COMMAND = "vtherm_smart_boiler"
# The floor circuit's curve, saved on the page (I28.9); the rest of its base through its form.
PAGE_KEYS = ("mixing_slope", "mixing_shift")


def mixing_changes(base: dict[str, object]) -> tuple[dict[str, object], dict[str, object]]:
    """The runner's base of the floor's circuit (``mixing.x``) split into what its form answers
    and what the page saves."""
    own = {key.removeprefix("mixing."): value for key, value in base.items()}
    page = {key: own.pop(key) for key in PAGE_KEYS if key in own}
    return own, page


async def mixing_base(ha: HA) -> int:
    """The floor's circuit back to its base; 1 where the instance has none or a save fails."""
    from run import MIXING_BASE
    from setup_instance import MIXING_ITEM, MIXING_ROLES

    role = (await ha.state(ROLE_ENTITY) or {}).get("state")
    if role not in MIXING_ROLES:
        print(f"this instance's role is {role!r} ({ROLE_ENTITY}): no mixing circuit")
        return 1
    entities = await ha.entities()
    control = await ha.state(entities["control"]) if "control" in entities else None
    if control is not None and control.get("state") == "on":
        print("control is on: switch it off and let the hand-back finish first")
        return 1
    form, page = mixing_changes(MIXING_BASE)
    entry = await ha.entry("vtherm_smart_boiler")
    result = await save_options(
        ha.rest,
        entry["entry_id"],
        form,
        (MIXING_ITEM,),
        required=list(form),
        note=print,
        # A scenario stopped half-way may have left the floor's curve steep: put back below, on
        # the page, which offers it only once the circuit follows its curve again.
        confirm=("floor_slope_kept",),
    )
    print(f"mixing, its form: {result.get('type')} {result.get('errors') or ''}".rstrip())
    if result.get("errors"):
        return 1
    view = await page_view(ha.ws_cmd)  # read again once the entry has reloaded
    circuit = next(
        (c for c in view.get("circuits", []) if c.get("control") == "mixing_valve"), None
    )
    if circuit is None:
        print("mixing: the page shows no mixing circuit")
        return 1
    if all(circuit.get(key) == value for key, value in page.items()):
        print(f"mixing, its curve: unchanged {page}")
        return 0
    answer = await ha.ws_cmd(
        {"type": f"{PAGE_COMMAND}/curve/save", "circuits": {circuit["id"]: page}}
    )
    print(f"mixing, its curve: {'saved' if answer.get('saved') else answer.get('errors')} {page}")
    return 0 if answer.get("saved") else 1


async def main(argv: list[str]) -> int:
    name = argv[0] if argv else ""
    if name == "mixing" and len(argv) == 1:
        async with HA() as ha:
            return await mixing_base(ha)
    if name not in BASES or set(argv[1:]) - {"--correction"}:
        print(__doc__)
        return 2
    changes = dict(BASES[name])
    if "--correction" in argv[1:]:
        if not CORRECTION_OFFERED:  # I22: no form asks it, so it would not be saved
            print(f"--correction: {CORRECTION_NOT_OFFERED}")
            return 2
        changes["comfort_correction"] = True
    async with HA() as ha:
        # The base of another role would break this instance's (the test session's review of
        # 2026-11-22: base.py gateway on the stand-alone gateway set its topology).
        role = (await ha.state(ROLE_ENTITY) or {}).get("state")
        if role != name:
            print(f"this instance's role is {role!r} ({ROLE_ENTITY}): not the {name} base")
            return 1
        entities = await ha.entities()
        control = await ha.state(entities["control"]) if "control" in entities else None
        if control is not None and control.get("state") == "on":
            print("control is on: switch it off and let the hand-back finish first")
            return 1
        entry = await ha.entry("vtherm_smart_boiler")
        result = await save_options(
            ha.rest, entry["entry_id"], changes, GATEWAY_ITEMS, note=print, page=ha.ws_cmd
        )
    print(f"{name}: {result.get('type')} {result.get('errors') or ''}".rstrip())
    return 0 if not result.get("errors") else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
