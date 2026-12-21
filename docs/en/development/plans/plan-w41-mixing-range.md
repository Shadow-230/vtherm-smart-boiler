# Plan W41 — A mixing valve that cannot be told to close

Status: where this item stands is on [the board](../plan.md).

Plainly: when a floor's mixed water is too hot, the plugin closes the mixing valve. Where a
controller runs the valve, "close" means writing the controller's lowest temperature. If that
lowest is above the circuit's maximum, the plugin writes nothing, yet says "valve closed". The
boiler's water is held down only 3 minutes later — and never, if the mixed water's sensor is lost.

## Start here

W41-D1 and W41-D2 are settled ("Decisions", below). The owner gave the word to build it on
2026-12-21, and every step is done. The item is aimed at the next release
([`plan-0.3.md`](plan-0.3.md), group G).

**Order with W42** ([`plan-w42-mixing-hand-back.md`](plan-w42-mixing-hand-back.md)): both change
`mixing_drive.py`. W41 first, then W42, **one pull request for both**.

## Where this comes from

- Finding **M-3** of the documents' check of 2026-12-21
  ([`plan-dr-docs-second-correction.md`](plan-dr-docs-second-correction.md), "What this plan does
  not build"). The drives are I28.4's ([`plan-i28-mixing-control.md`](plan-i28-mixing-control.md)).
- The plan's critique of 2026-12-21, checked in the code by the main session: cut to the smallest
  safe version. An earlier cap on the controller's shown target alone and a simulator service for J4
  were dropped.
- Raw notes: `research/2026-12-21-w41-mixing-range-notes.md` (git-ignored).

## Facts

Verified on `qas` 6d564213 by reading the code (paths under
`custom_components/vtherm_smart_boiler/`); nothing was reproduced by a test. "A" is a controller
that takes a target temperature, "B" a valve that takes a position.

1. The range is read afresh whenever A writes (`mixing_drive.py:317`, `:97-117`). The form refuses a
   lowest above the maximum (`:127-137`) only when the circuit is saved. Nothing checks it later.
2. Too hot is the maximum + 2 K for 60 s (`core/mixing.py:197-218`). `target_wanted(closed=True)`
   then gives nothing (`:264-266`) and nothing is written (`:291-292`). The alarm and the journal
   say "closed" all the same (`mixing_drive.py:227-240`).
3. A circuit closed for safety claims nothing (`core/controller.py:1485-1486`). If only the floor
   called, the main curve now applies (`:1504-1508`): the boiler's water may even **rise**.
4. The cap of the boiler's water at the circuit's maximum comes 180 s after the trip, and only on a
   hot reading (`core/mixing.py:203-216`): **never with the sensor lost**. It acts at the next
   step, without the ramp (`core/controller.py:1085-1088`, `1784-1789`), and wins over the boiler's
   lowest water (`core/limits.py:139-144`).
5. A close goes out at once only if it is below the value **written** (`core/mixing.py:299`). With
   30 written, 60 shown and a lowest of 45, it would wait for the ordinary interval.
6. The hand-back ignores the range (`core/mixing.py:311-317`). Home Assistant 2026.11.3 rejects a
   value outside it (`number/services.py:16-30`, `input_number/services.py:37-41`,
   `climate/services.py:151-153`), so it is tried at every step for ever.
7. **The same fault on B:** a close whose write fails — the valve unavailable, a `number` whose
   lowest rose above 0, a `valve` that lost its position — is only tried again
   (`mixing_drive.py:415-419`). With the sensor lost too, as when both sit on one device, the cap
   never comes, and the valve stands where it stood.
8. **A lost link to A is no such danger.** The controller runs its own loop, on a target at or below
   the maximum. A cap there would hold the radiators at the floor's maximum for a whole network
   outage, for nothing.
9. Not affected: the boiler's setpoint entity, whose range is a blocker at every step
   (`control.py:2490-2491`); the modulation, no longer written (`transport/writers.py:44`); a relay.
10. Wolf locks the boiler when the limiter behind its mixer opens; Viessmann and Danfoss close the
    valve on a lost sensor ([literature](../../specification/literature.md), "A circuit behind a
    mixing valve"). **No new value is set**: 2 K, 60 s and 180 s stay.

Assumed: how a controller comes to change its range — other firmware, another heating mode. No case
was seen.

## Decisions

Settled on 2026-12-21 from published sources, by the owner's rule of that day: open questions are
answered from the literature, and the owner is asked only where it is silent. The options stay below
as they were weighed; the owner may overrule either. The sources are in
[literature](../../specification/literature.md), "A circuit behind a mixing valve"; what was read:
`research/2026-12-21-next-release-decisions-literature.md` (git-ignored).

- **W41-D1: (a), at once.** Where the mixer does not close, the makers' second stage does not wait:
  Wolf's module MM (p. 7) has the limiter lock the whole boiler, as without it a fault can crack the
  floor; ESBE's 90C switches the circuit off above its maximum until the water is below it again; EN
  1264-4 (§4.2.2.5.1) asks for a safety device independent of the control. Holding the boiler's
  water at the circuit's maximum is the milder form of the same: the radiators keep some heat.
- **W41-D2: (a), after 180 s.** A lost flow sensor closes the valve at Danfoss (A230, pp. 25, 28),
  Viessmann (codes 40, 44, 48, 4C) and tekmar (354, p. 11); where the close cannot go out, Wolf's
  second stage is what is left. The 180 s is today's value, from an actuator's 120 s.

### W41-D1 The controller cannot close the valve: what protects the floor

This is when the controller's lowest temperature is above the circuit's maximum, and the mixed water
is too hot; or its sensor is lost while the controller shows a target above the maximum, or has
never shown one. A lost sensor with a target at or below the maximum is no such danger: the
controller goes on with its own loop (fact 8), and a hold there would cool the radiators for as long
as the sensor stays lost, for nothing.

- **(a) Recommended. The boiler's water is held at the circuit's maximum at once.** Waiting
  helps only a valve that is moving; this one was told nothing. The hold ends once the mixed water
  is back at or below the maximum **and** the controller shows a target at or below it (its last
  one shown, where it shows none now). With the sensor lost, it ends when the controller shows such
  a target, or when a reading returns.
  *In a house:* the floor gets water no hotter than its own maximum. The radiators on the same
  boiler get no more than that either, so on cold days their rooms get cooler: until the water has
  cooled, if the controller's target is fine; until someone lowers that target or puts the range
  right, if it stands above the maximum. The hold also wins over the boiler's lowest water: a
  low-temperature or standard boiler may run below it meanwhile, with condensation it is not built
  for. Today's hold does the same, but only after a hot reading; this one does not always need one.
- **(b) As today:** held 3 minutes later, never with the sensor lost. *In a house:* minutes of
  too-hot water in the floor, or longer; only its safety limiter protects it.

**Added after the code's critique (2026-12-21).** A hold that began with too hot water goes on when
the sensor is then lost, whatever target the controller shows: it ran too hot with that target, so it
was not regulating, and the last known water was above the maximum. "With the sensor lost, it ends when
the controller shows such a target" holds only for a hold that a lost sensor began. It ends once a
reading returns and the two conditions above are met. The journal's entry says that a safety close was
asked for, not that the valve closed.

### W41-D2 A position valve that does not get the close, with the sensor lost

- **(a) Recommended. Held after 3 minutes.** When a safety close has not gone out to a position
  valve for 180 s and the sensor is lost, the boiler's water is held at the circuit's maximum until
  the close goes out or the sensor is back. *In a house:* a short network loss changes nothing.
  In a long one the floor is safe, and the radiators get no more than the floor's maximum until the
  device is back. A controller is left out (fact 8).
- **(b) Leave it.** *In a house:* the valve stays part open while the boiler's water follows the
  weather; only the floor's limiter protects.

## What is built without a question

- **The lowest, downwards only.** At a safety close the controller's lowest is written if the
  controller shows a higher target, at once (compared with what it shows, not with what was
  written). If it shows a lower one or none, nothing is written: a "close" never opens the valve.
  This is the one write above the circuit's maximum; the hold covers it.
- **The hand-back into the range, once.** The target found, capped at the maximum, is moved into the
  controller's range. If the whole range is above the maximum, the rule above applies. Then the
  drive has let go; a write that fails is tried again, as today.
- **One repair issue** (warning) per circuit: the circuit, the controller, its lowest and the
  circuit's maximum. It comes once the range has been wrong for a minute while control is on, and
  goes when the range is right, or at control off. Control is not refused: handing the boiler back
  could give the floor hotter water, and would stop the heating of a house without a thermostat.
- **Two alarm names lose their ending "valve closed"**, untrue where nothing closed: "Control: mixed
  water too hot" and "Control: mixed water's sensor lost". The name is quoted in the guide only; no
  test, page or runner quotes it. The entity IDs stay. The page's two explanations say "the valve is
  closed" and are reworded.

## Steps

`sb-coder` **on Opus** and `sb-test-writer` side by side, then `sb-docs-writer`.

- ✅ **W41.1 — `core/mixing.py`.** Whether the controller cannot close (lowest above the maximum;
  an unknown lowest does not count); the close downwards only, urgent against the shown value; the
  hand-back into the range; the hold's start and end for D1 and D2, beside `Safety.stuck`, which
  stays. Pure, and safe against a clock set back (`_since`). The module's docstring too.
- ✅ **W41.2 — `mixing_drive.py`, `control.py`, texts.** `capped` and the alarm "does not close" follow
  the hold; `core/controller.py` needs no change. B's close counts as gone out once its write went
  through. The issue as `_show_mixing_margin` (`control.py:3869`). `translations/en.json:3172`,
  `:3175`, `pl.json`; `frontend/translations/*.json:667-669`.
- ✅ **W41.3 — tests**, below.
- ✅ **W41.4 — docs** (English and Polish): `scope.md` "Its safety, for both drives" (`:530-542`;
  Polish `:556-570`), "The hand-back" (`:560-563`; `:588-593`), the table row (`:1764`; `:1864`);
  `user-guide.md` "The valve's safety" (`:1291-1305`; `:1351-1365`), the alarms (`:2840-2842`;
  `:2948-2950`), the repair issues (after `:2865`; `:2973`); `technical.md:480-497` and its twin.
  `CHANGELOG.md`, `[Unreleased]`, **Fixed**:
  "**Mixing valve**: where a controller's lowest temperature is above the circuit's maximum, the
  boiler's water is held at that maximum as soon as the valve should close, and a repair issue names
  the controller. A position valve that cannot be reached while the mixed water's sensor is lost
  does the same after 3 minutes. Before, the water was held only 3 minutes after a hot reading, and
  never without the sensor. The alarms "mixed water too hot" and "mixed water's sensor lost" no
  longer say "valve closed"."

## Tests

Each asserts what is written to the valve and to the boiler, the alarms and the issue. Maximum 40 °C.

**`tests/core/test_mixing.py`**

- Lowest 39.9, 40.0, 40.1; 104 °F; missing, text, NaN: unknown, today's 10 °C.
- Lowest 45: shown 60 → 45; shown 45, 35, unknown → nothing. **Written 30, shown 60 → 45 at once.**
- Hand-back: found 35 in 45–80, shown 60 → 45; shown 30 → nothing, let go; found 38, highest 36 →
  36; normal range → as today.
- The hold: start; end only with both conditions; shown unknown → the last shown; the sensor lost
  with 45 shown, with 35 shown, with none ever shown; the sensor back; a clock set back. B: 179 s, 180 s; the close gone out → ends.

**`tests/integration/test_control_mixing.py`, `test_mixing_drive.py`** (the test's number service
rejects a value outside the range, as Home Assistant does)

- The range changed to 45–80 while held at 30, then too hot: the next step the boiler's setpoint is
  40, never higher until the hold ends; also with only the floor calling (fact 3).
- **Tripped once, cooled, the controller showing 35 → the hold gone, the radiators back on their
  curve.** The same, showing 45 → the hold stays; lowered to 35 → gone.
- The sensor lost (unavailable, unknown, NaN, stale), range wrong, the controller showing 45 → held;
  lowered to 35, or a reading back → gone. **Showing 35 from the start → no hold**, the radiators on
  their curve, the issue up.
- **A unavailable for an hour with the sensor lost, range right → no hold.** B the same → held after
  180 s; the valve back → 0 % written, the hold gone. B's `number` with lowest 10; a `valve`
  without its position.
- **A boiler whose lowest water is 50 °C → its water is 40** while held, then back above 50.
- Range wrong, water fine: nothing written, no hold; the issue after a minute, not before; gone with
  the range right and at control off. The controller showing 60 with no hot water: no hold.
- Lowest and highest swapped, a unit that is no temperature, the entity gone: no crash, no value
  above the maximum written, today's 180 s for hot water.
- A `climate`, an `input_number`, a °F entity: one close each. Two circuits: the lower maximum holds.
- Control off and a restart with the range wrong: handed back once, nothing repeated.
- Today's `test_too_hot_closes_then…` unchanged.

**Texts:** `tests/test_translations.py`, `tests/test_frontend.py`.

## J4

To repeat, as their code runs through the changed functions: **MV1**, **MV4**, **MV5**, **MV6**, on
both mixing instances. **None can bring the wrong range about**: the simulated controller's range is
fixed at its start (`sim/custom_components/boiler_sim/number.py:196-201`), and a maximum below it
cannot be saved. The in-process tests above cover it, with the real control and Home Assistant.

## What it does not build

- Any change to 2 K, 60 s, 180 s, the valve's loop or the claims.
- A check that a valve moved after its close went out while the sensor is lost: not knowable.
- The board's rows and `references.md`: the main session's.
