# Plan 0.2.5 — The fixes before 0.3

Status: gathered on 2026-12-15/16 from the owner's decisions of 2026-12-15 ("the fixes first, as
0.2.5; the bigger part later"). Nothing here is started. An item that needs it gets a step plan of
its own (`plan-0.2.5-<item>.md`); each is built only at the owner's word, through the flow of
`CLAUDE.md`, "Building a step with subagents". History once built: only the ✅ of a finished item
is added. What comes after 0.2.5 is in [`plan-0.3.md`](plan-0.3.md), "Releases after 0.2.5".

## Start here

For a session that picks 0.2.5 up:

1. 0.2.4 is released. `dev` already holds two changes for this release, their changelog entries
   under `[Unreleased]`: pull request #503 (the tests on VT 12.1.1 and SmartPI 1.1.3, Home Assistant
   2026.11.0 or later, the user guide on SmartPI 1.1, J4's new scenario V10) and W22's release
   naming (`plan-0.3.md`, W22).
2. Build in the order below. Items 1–3 and 6–8 change nothing in control. Items 4 (I23.5) and 5
   (W18, which removes writes from the hand-back and the stop; its step plan,
   [`plan-0.2.5-w18.md`](plan-0.2.5-w18.md)) are on the control path: each gets its step plan, its
   critique and its negative tests first.
3. The facts checked in the literature and in the interfaces' documents on 2026-12-15 are summed up
   under each item. The raw notes are in `research/` on the owner's machine only (git-ignored):
   `2026-12-15-0.2.5-literature-check.md`, `2026-12-15-order-proposal.md`,
   `2026-12-15-curve-axis/`, `2026-12-15-case-vt-calls-no-room.md`.
4. The main checkout's `vendor/` links point to VT 12.1.1 and SmartPI 1.1.3 since 2026-12-15 (the
   owner's word), so the next deploy to the test Home Assistant installs them.

## The owner's decisions of 2026-12-15

- **0.2.5 holds the fixes**; anti-cycling, the boiler's data and the rest follow in later releases
  (`plan-0.3.md`).
- **W30:** the axis hint "warmer to the right" stays (D1, option a); the "lowest" label moves to
  the left (D2, option a).
- **"Experimental" goes** from the plugin's texts and documents. Control works as today: off until
  the user switches it on, and "Monitoring only" stays. Removing the monitoring mode itself is for
  later (`plan-0.3.md`, "Releases after 0.2.5").
- **I23.5 is built**, in 0.2.5 (`plan-0.2-i23.md`, "For consideration").
- **Hot water:** the plugin still writes nothing to hot water (I22). The user guide gets an example
  automation per route; for the OTGW, raising the setpoint and putting it back is the main example.
- **W9** (valves held open through the pump's overrun) is kept, with a narrow exception in scope
  §9 (item 6 here); it is built later.

## Work items

### 1. W31 "Boiler now" drawn as the boiler really is ✅

From `plan-0.3.md` (W31, the owner, 2026-12-15, after a case: VT's power threshold met at 290 W
against 200 W with no room device open, the boiler called and its burner off for minutes, while
the drawing showed heating).

- **A call is not heating.** Heating is drawn only while the burner burns for heating (the flame,
  hot water apart). Called with the burner off, the boiler is drawn called and waiting, its water
  not as being heated: reaching VT's threshold does not mean the boiler started. In OpenTherm, CH
  enable, CH mode and the flame are separate status bits (OpenTherm 2.2, §5.3.1).
- **Water flows where it really goes.** It is drawn moving only while a pump signal the user
  mapped says a pump runs (the plugin's pump-running signal: for example EMS-ESP's heating pump, or
  a smart plug's power). Without one, it is not drawn as moving: the plugin does not know. Neither
  EMS-ESP's `heatingactive` (heat and flame, EMS-ESP 3.8.6) nor OpenTherm's CH mode ("CH active")
  says the pump runs. Water goes into a room's radiators or floor only while a room device of that
  kind in that circuit is open.
- **The words and icons say the same as the drawing** (the owner, same day). With the burner off,
  the boiler's status shows no lit flame and does not read as heating: "Control: Heating" names the
  command passed on, not the boiler at work, and says so, or gives way to "called — the burner
  waits". A circuit reads "takes heat" only while the burner burns for heating and a room device in
  it is open. Otherwise: "circulates, no room the plugin sees takes heat", or "takes no heat". The
  words say "the plugin sees": a bypass, or rooms VT does not control, may take water.
- It replaces two rules of `frontend/src/schematic.ts` — the call as heating (`modeOf`) and the
  only circuit taking the boiler's water whenever the boiler heats (N22) — and the status and
  circuit texts built on them, on the Boiler page, its cards and the VTherm Dashboard's "Boiler
  now".
- Tests: each state (called and burning; called and waiting; hot water; pump signal on, off,
  missing; room devices open, closed, unknown) in vitest, and the page in Playwright.
- J4: DB1 mounts "Boiler now" in a real browser; it checks that it draws, not what it shows.

### 2. W30 The heating curve drawn with the usual axes ✅

From `plan-0.3.md` (W30, the owner, 2026-12-15). A draft step plan and its critique:
`research/2026-12-15-curve-axis/` (git-ignored).

- The outdoor temperature rises from left to right and the water upwards, so the curve falls to the
  right. This reverses I10's "as boiler manuals draw it, warmer on the left" (`plan-0.2-i10.md`).
  One function sets the direction (`frontend/src/curve.ts`, `place()`); the card, a mixing
  circuit's curve and the VTherm Dashboard's tab use it.
- D1 (a): the axis keeps a short hint, now "Outdoor temperature ({unit}), warmer to the right — up:
  water ({unit})" and its Polish twin.
- D2 (a): each limit label goes to the end of the chart where the curve is far from its line —
  "highest" at the right (warm end), "lowest" at the left (cold end), above its line.
- Marks above +20 °C outdoors (the boiler's mark with control off in summer) would fall past the
  right edge: the drawn axis is stretched to the warmest mark.
- **The literature (2026-12-15): both directions are common.** Warmer on the left: Vaillant, a
  German textbook (Springer 2020, p. 206), SwissEnergy's chart for digital controllers. Colder on
  the left: Danfoss, Remeha, Weil-McLain, DOE/NREL, an IBPSA 2025 paper, SwissEnergy's chart for
  analogue controllers. EN 12098-1's figure is not in its free preview. So no text says "as boiler
  manuals draw it", either way; the changelog says the curve was drawn warmer on the left, "as some
  controllers draw it". The hint "warmer to the right" is needed all the more.
- D3, in its step plan: the README's curve pictures, real screenshots retaken from the test Home
  Assistant in a session the owner starts (recommended), before the release.
- J4: none (drawing only).

### 3. "Experimental" removed ✅

- Where (on `dev`, 2026-12-15): the settings (`translations/en.json` and `pl.json`: the control
  step's title, the field "Control device", the description of "Control on"); the control entity's
  name "Control (experimental)" and its attribute `experimental` (`binary_sensor.py`); the
  Overview's label (`frontend/src/overview.ts`, `control.experimental`); README and README.pl (the
  box "Control is experimental"); the user guide, EN and PL (about ten places each); scope's row
  "Control | off; …" (its "opt-in" stays).
- No change in behaviour: control stays off until the user switches it on; "Monitoring only" stays.
- The entity's new name changes its entity id only on new installations; an existing one keeps
  its id, so users' automations keep working. The release note says so.
- Tests: the translation keys' parity, the settings' texts, the entity's attributes.
- J4: none.

### 4. I23.5 A settings save without a hand-back where the write path lapses by itself ✅

From `plan-0.2-i23.md` (I23.5); built at the owner's decision of 2026-12-15.

- **Today:** every settings save reloads the plugin, and a reload hands the boiler back. On a
  stand-alone gateway a hand-back stops heating: the owner's first day under control had three
  saves and three extra burner starts.
- **To build:** at a reload whose saved settings keep control allowed, with the same write path and
  connection, no hand-back where the plugin's setpoint lapses by itself (the built-in OTGW, through
  `opentherm_gw` or its firmware over MQTT; EMS-ESP; a picked entity declared expiring). Where the
  device holds the last value (ESPHome, a held entity, a relay), the hand-back stays.
- **Facts checked on 2026-12-15:**
  - OTGW with an OpenTherm thermostat: `CS` lapses within about a minute (it must be repeated at
    least once a minute, CLAUDE.md, "Verified facts") and the thermostat's own value passes again:
    the boiler returns to its own control.
  - OTGW stand-alone: on the lapse the boiler stops heating. That is the same as a hand-back, only
    up to a minute later; the step plan words it so, not "returns to its own control".
  - The OTGW's `CH=` and `MM=` never lapse (PIC 6.6; `CH=0` kept until `CH=1` or a reset): a
    reload without a hand-back leaves them as they were. The step plan says what each holds at
    that moment, and what follows if the plugin never comes back.
  - EMS-ESP: `selflowtemp` lapses within about a minute (EMS-ESP's documents; a user's test in its
    issue 376); the boiler then fires at its panel's own flow temperature, which the guide tells
    users to set high (the boiler takes a bus setpoint only below it). The hand-back on EMS-ESP is
    itself a lapse (its timeout, 60 s): the gain there exists only if the new instance writes again
    within the minute.
- **Negative tests:** a reload that fails; one that changes the write path or the connection; one
  that switches control off; one during a hand-back owed; a reload slower than the lapse (60 s) —
  on a stand-alone OTGW a stop, on EMS-ESP a fire at the panel's temperature — then control taken
  up cleanly.
- It changes the safe hand-back's "every exit" (scope; K4): the step plan brings scope's text in
  line, EN and PL.
- J4: a scenario that saves the settings during control and sees no hand-back and no stop on the
  simulated gateway, named in its step plan from the runner's code (`devenv/j4/*.py`); where none
  can, the step plan names what covers it instead.

### 5. W18 The legacy modulation-cap release code goes ✅

- The cap existed only in 0.2.3-beta.1 (opt-in), which is no longer on the releases page. Its
  release code is `modulation_cap.py` and parts of seven modules. Whether every install that
  had a cap in force has released it cannot be known; where a store still says so, a one-time
  warning in Repairs tells how to clear it ([`plan-0.2.5-w18.md`](plan-0.2.5-w18.md), W18-D2 b).
- An install of 0.2.3-beta.1 with the cap on that skips every later version would keep the cap on
  the boiler: the OTGW's `MM=` never lapses. The upgrade note says: "from 0.2.3-beta.1, install
  0.2.4 first".
- Old stores and options must still load. Tests: the in-process upgrade tests.
- J4: Y1 (from beta.1, a cap in force: no modulation command, the warning) and Y2 (from beta.2:
  no warning), as [`plan-0.2.5-w18.md`](plan-0.2.5-w18.md) says.

### 6. W19 The documents brought in line ✅

From `plan-0.3.md` (W19):

- forecast planning (FC2) is parked, but scope §7 ("Features by stage" and its forecast roadmap)
  and the README's roadmap still list it; the README's roadmap follows the releases of
  `plan-0.3.md`;
- the warning for zones the boiler does not feed was struck (scope, 2026-10-10), but scope §11
  still says it "comes in 0.3";
- "two circuits at once (0.3)" (scope §11, `plan-0.2-i6.md`) and "a second circuit through the
  boiler (CH2) later": both follow `plan-0.3.md` (any circuit layout, the owner's second priority);
- `technical.md` says a request to VT's author asks for VT's two thresholds, while I14 says the
  draft was deleted and never sent;
- **scope §9, the narrow exception for W9** (the owner, 2026-12-15): the rooms' valves held open
  only through the boiler pump's overrun after a heating burn, opt-in and off by default; on any
  failure the valves follow VT. Everything else about the rooms' valves stays excluded.
- EN and PL alike. J4: none.

### 7. Example automations "heat hot water now", per route ✅

- The rule stays (I22): a press raises the request (the binary sensor "Hot water: heat-now
  request", the button, the action); the user's automation acts; the plugin writes nothing to hot
  water. The guide's generic example (I25.2) is the base: the raise is the normal value plus the
  step, under the entity's own maximum, put back at the request's end, at Home Assistant's start
  and after 10 minutes above it with no request on (`tests/integration/test_guide_hot_water.py`).
- In the user guide's hot-water section, EN and PL, one variant per route, keeping that safety net:
  - **OTGW (main example):** raise the hot-water setpoint and put it back
    (`opentherm_gw.set_hot_water_setpoint`, or its firmware over MQTT). The gateway stores every
    `SW=` in its EEPROM (PIC 6.6). A note only: the gateway's own one-time charge `HW=P` is not
    stored, but its author marks it experimental, it works only on PIC16F1847 firmware, and it was
    not tried here; `opentherm_gw`'s `set_hot_water_ovrd` does not take `P` (Home Assistant
    2026.11.3), so it goes through `send_transparent_command`, or MQTT `hotwater` = `P`. `HW=0`,
    `HW=1` and `HW=A` are stored in the EEPROM: not for an automation.
  - **EMS-ESP:** raise `dhw/seltemp` and put it back (EMS-ESP 3.8.6; EMS-ESP's own advice). The
    guide's current `dhw.onetime` example goes: EMS-ESP's documents say the one-time charge "is not
    recharging on call as most people expect" — it charges only below the setpoint minus its
    hysteresis.
  - **ESPHome OpenTherm:** raise its hot-water setpoint number and put it back; there is no
    one-time charge.
  - The step is the user's boiler's own switch-on difference plus a margin, read in the boiler's
    settings. Makers' defaults: Vaillant 5 K, Buderus 5 K (range 2–20 K), Remeha 6 (range 2–15).
- Not checked (2026-12-15): whether boilers keep the hot-water setpoint (OpenTherm ID 56, EMS-ESP
  `seltemp`) in persistent memory; how long the raised setpoint must hold before a charge starts.
- Tests: the guide's examples run as written, EN and PL alike. J4: none.

### 8. `tests.yml`'s header comment ✅

- It still names VT 12.0.0 and SmartPI 1.0.2; #503 moved the pins to 12.1.1 and 1.1.3. A push that
  changes `.github/workflows/` needs the owner's one-time `workflow` scope (CLAUDE.md), consented on
  2026-12-15 and granted at that push.

### 9. J4 before the release, started by the owner ✅

- Proposed scenarios (`research/2026-12-15-order-proposal.md`), each confirmed from the runner's
  code before the run: V10 (VT 12.1 cancels its activation delay without a word and starts it
  afresh), V3, R18, V6, R19, V2, E5, the restarts B3 and B6, a long control run L1, DB1 for W31, and
  item 4's scenario.
- Before it: the VTherm Dashboard 0.4 or later on the test instances (SmartPI 1.1.3 needs it); the
  `vendor/` links are already moved.

### 10. The release ✅

- Prepared on 2026-12-16 from `qas` 46eb16c2.

- The owner's format (CLAUDE.md, "How a release is made"): Changed, Fixed, Diagnostics.
- The upgrade note leads with: Home Assistant 2026.11.0 or later — VT 12.1.1 needs it; the
  plugin's, VT 12.1.1's and SmartPI 1.1.3's `hacs.json` all say 2026.11.0 —; on 2026.10.x, stay on
  0.2.4. Then: "tested on VT 12.1.1 and SmartPI 1.1.3"; "from 0.2.3-beta.1, install 0.2.4 first";
  the control entity's new name.
- The changelog's entry for W30 says the curve was drawn warmer on the left, "as some controllers
  draw it".
