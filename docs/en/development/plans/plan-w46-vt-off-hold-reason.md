# Plan W46 — The reason shown while VT's "off" is held

Status: where this item stands is on [the board](../plan.md).

Plainly: after VT's central boiler stops asking for heat, the plugin keeps heating for a short
hold (30 to 180 s), on purpose (I12.23, I26). During that hold, Control state's reason says
"VT's central boiler asks for heat". It no longer does. The drawing beside it says, correctly,
**burning · no room calls**. This plan gives the hold a reason of its own, as the hold through
VT's activation delay already has. Nothing changes in what is written to a boiler. It also adds a
J4 scenario that checks the reason and the readings the drawing uses, at three moments, and puts
one line of the board right.

## Start here

Every step is done: built, challenged, its small local tests passed, its pull request opened.
The plan was written and challenged first; the owner's go-ahead of 2026-12-22
("Tak" to writing the plan and making the fix with J4's check as one pull request into `qas`) is
its approval (🔒). W46-D1 to W46-D4 are settled below, from published sources or the house rules;
the owner may overrule each. No other decision is open. The critique's findings, each checked in
the code by the main session, are in "The critique" at the end.

## Where this comes from

- J4 on `qas` 4d5c1657 (2026-12-22; 14 runs, all passed) noted two things for the code, as the
  main session reported them: (1) on the Overview, "VT's central boiler asks for heat" stood beside
  the drawing's "burning · no room calls" for about 2.5 minutes, as VT called three more times;
  (2) no J4 scenario checks "Boiler now"'s texts — the session checked them by hand, in English
  and Polish. The session's own notes are not in the repository (assumed as reported).
- The owner's word "Tak" (2026-12-22) to the proposal: a reason of its own for the hold, translated,
  as `activation_delay_held` is; an automated J4 check in three states; the board's W42 line.
- [`plan-i26-off-hold.md`](plan-i26-off-hold.md) (the hold, its length) and
  [`plan-i23-activation-delay.md`](plan-i23-activation-delay.md) (the hold through VT's delay and
  its reason); [`plan-w45-boiler-now-no-call.md`](plan-w45-boiler-now-no-call.md) (the drawing's
  words). None of their rules changes.
- Raw notes: `research/2026-12-22-w46-vt-off-hold-reason-notes.md` (git-ignored).

## The owner's decisions (2026-12-22)

- The hold itself stays as it is: when it applies, how long, what it writes (I12.23, I26).
- It gets a reason of its own, in English (`translations/en.json`, the source) and Polish.
- An automated J4 check of the header's reason and the readings the drawing uses, in three
  states: VT calls; the plugin holds after VT's "off"; nothing calls.
- The J4 runner's files (`devenv/j4/`) are the main session's; their tests are the test writer's.
- The board's W42 row is put right; W46 gets its own row.

## Facts

Verified by reading the code on `qas` 4d5c1657; nothing was run. Plugin files are under
`custom_components/vtherm_smart_boiler/`, page files under `frontend/`.

### Where the reason comes from

1. **The hold of VT's "off".** `follow_vt` (`core/controller.py:1256-1293`) returns
   `VtFollowed(True, off_since, wait_since)` while VT's "off" is held (`:1290-1291`): VT's helper
   off, the last step heated, the hold in force not yet over. The hold through VT's activation
   delay returns `through_delay=True` (`:1288-1289`). `VtFollowed` has no field for the first
   (`:598-607`).
2. **Only the second reaches the reason.** The step keeps `through_delay` as
   `ControlState.vt_delay_held` (`:567-570`, set at `:841-846`). `_want_heat`
   (`:1333-1366`) returns `ACTIVATION_DELAY_HELD if held else DEMAND` while `demand.wanted` is true
   (`:1359-1360`). VT's held "on" becomes `demand.wanted` through `boiler_demand(..., vt.heat, ...)`
   (`:847`). So the hold of VT's "off" says `demand` today.
3. **Both heating paths** call `_want_heat` the same way: the water path (`:1068-1071`) and the
   relay path (`:1213-1215`). The reason goes into the step's `reasons` (`:1159-1165`; relay
   `:1217-1221`).
4. **When there is no hold** (`:1284-1285`, `_flows` at `:1296-1301`): VT's helper on or not
   known; the last step did not heat (control off, handed back, idle, the boiler's fault); VT's
   central mode "Stopped" or the outdoor cut-off holding (`stopped`, `:839`); the flame off, or hot
   water on. The flame not known counts as burning (`_flows`), so the hold runs by time. A hold in
   force of 0 holds nothing (`now - off_since < 0` is never true, `:1290`). A start later than the
   step (the clock set back) counts from that step (`clock_start`, `:1286`).
5. **The hold in force** is `hold_in_force(inputs.vt_off_hold_s)` (`core/off_hold.py:145-151`):
   0 to 180 s (`NO_HOLD_S`, `MAX_HOLD_S`, `:56-59`); the default 120 s where the value is no finite
   number, a truth value included (`_finite`, `:280-281`).
6. **Where the plugin does not decide.** The fault, decision 3 (no room known, VT not known) and
   the recognition period give their own reasons before `_want_heat` (`_decide`, `:868-893`;
   `_want_heat`, `:1352-1366`).
   With no room known `demand.wanted` is `None` (`core/demand.py:79-80`), so no hold reason can
   come then.
7. **The order in `_want_heat`.** A circuit run by other automation asking (`asking`) is looked
   at only after `demand.wanted` (`:1359-1362`): while VT's "on" is held, the hold's reason wins
   over `circuit_asks`, as `activation_delay_held` does today.
8. **What is written does not depend on the reason.** The command is `BoilerCommand(want_heat,
   setpoint)` (`:1169`; relay `BoilerCommand(want_heat, None)`, `:1225`); `heat_reason` names,
   it does not decide. The Heat call
   (`core/boiler_call.py:60-81`) is "called" in `HEATING` and `FALLBACK`, whatever the reasons.

### Who reads the reasons

9. **Control state** shows `reasons` and `reasons_text` (`sensor.py:938-942`), neither recorded
   (`:898-901`). The text is a plain look-up of
   `entity.sensor.control_state.state_attributes.reasons.state.<code>`, English where the
   language has none, the code itself where no text exists (`entity.py:84-102`). Texts take no
   values: a reason cannot name a number in its text. Beside them, `vt_off_hold_s` and
   `vt_off_hold_source` already show the hold in force (`sensor.py:977-980`).
10. **The translations** list every reason (`translations/en.json:1701-1735`, `pl.json` the same
    lines); `demand` at `:1714`, `activation_delay_held` at `:1726`. `tests/test_translations.py:1112`
    holds that list equal to `Reason`, in every language.
11. **The Overview** (the plugin's page, and its tab in the VTherm Dashboard) shows the reasons
    under its title (`frontend/src/overview.ts:247-248`, `:392`; `live.ts:127-156`): each code by
    the plugin's own text in the user's language; where one has none, Control state's
    `reasons_text`; where that is not a string, nothing.
12. **"Boiler now" shows no reasons.** Its strong line is the burner's words (`heatWords`), and
    "Control: …" shows Control state's state only (`dashboard-widgets.ts:937-938`). So the J4
    note's "header" is the Overview's status. (The task said the widget shows them too; the code
    says it does not.)
13. **The drawing's "burning · no room calls"** (`boiler-now.ts:497-505`, `schematic.ts:312-324`)
    reads: the moment is now, **Calling for heat** is 0, its `calling_zones` and `calling_circuits`
    are empty lists, Control state's `unknown_zones` is an empty list, and VT's helper is `off`.
    It does not read the reasons.
14. **The journal** keeps the step's reasons on its entries (`core/journal.py:367-388`); the page
    names each by the same texts (`frontend/src/journal-view.ts:221-224`). Only
    `activation_delay_held` starts an entry of its own (`DELAY_HOLD`, `:373-374`, `:398-399`).
15. **The others**: the AI tools list the reasons with their texts (`llm.py:551-553`); the
    diagnostics download holds them in `control.status` (`diagnostics.py:112-116`) and the hold's
    working-out in `vt_off_hold` (`:129`, `:205-224`). Nothing in `control.py`, `sim/`, `tools/`
    or the page tests for the code `demand` (searched).

    Every reader, with what the new reason does to it (checked 2026-12-22):

    | Reader | Where | With `vt_off_held` |
    |---|---|---|
    | Control state's `reasons`, `reasons_text` | `sensor.py:938-942` | follows: the new code and its text |
    | The Overview's status | `overview.ts:247-248`, `live.ts:127-156` | follows: the plugin's text |
    | The journal's entries | `core/journal.py:367-388` | follows on an entry written during the hold (a water entry); no new kind |
    | The AI tools | `llm.py:551-553` | follows: the reasons with their texts |
    | The diagnostics download | `diagnostics.py:112-116` | follows: `control.status.reasons` |
    | The Heat call, **Gives no heat** | `core/boiler_call.py:56-80` | unchanged: `HEATING` is called (`:70`) before any reason is read |
    | The analyses: starts, stops, long runs | `core/starts.py:664`, `:681`, `stops.py:384`, `long_run.py:774` | unchanged: their `demand` is the rooms' demand in percent (`Fact("demand", …)`), not the reason; a held burn is the burn it continues, counted once, as today |
    | The day chart's lane `demand` | `frontend/src/timeline.ts:79`, `:104` | unchanged: the heat-demand entity, not the reason |
    | J4's runner | `devenv/j4/` | reads `demand` only while VT calls (fact 22); `judge_held` looks only for `activation_delay_held` (fact 17) |
    | The browser tests' settings answers | `tests/integration/test_e2e_fixtures.py` | unchanged: no reason in them |

    Existing tests (searched 2026-12-22): every test in `tests/core/` and `tests/integration/` that
    asserts `demand` asserts it while VT calls — VT's helper on, or back on after a hold
    (`test_controller.py:1830`, `test_control.py:1471`, `:1555`) — and stays. None asserts it at
    a step of the hold of VT's "off". The in-process stand-ins that report it there change
    (fact 21; W46.6).
16. **VT's helper turns off often.** J4 on `qas` 9924a54 saw it go off 96 times a day at VT's
    15-min cycle (`core/controller.py:255-256`).

### J4

17. **Scenarios that already bring the hold about**, with the burner burning, and judge no reason
    in it: V8 and V9 (`devenv/j4/vt_boiler.py:817-886`, `:903-990`: the rooms still call, VT's
    threshold raised above any count, one look `held` 10 s into the hold); V6 and R19
    (`delay_hold`, `:458-528`: the looks of VT's "off" before its wait); R1 on the relay
    (`paths.py:156-187`, the rooms satisfied). `judge_held` looks only for
    `activation_delay_held` (`vt_boiler.py:377-455`).
18. **None brings about "every room satisfied, the hold running, the burner burning" on the
    gateway and looks at it.** V2 sets the rooms satisfied (`rooms(calling=False)`, `:114-125`:
    setpoints at 15 °C) and waits up to 420 s for VT's cycle to end its pulses (`:144`).
19. **Looks.** `look()` (`:311-322`) reads VT's helper, Control state and its reasons, the Heat
    call and whether heat flows; `heats_and_burns` (`:325-327`). The runner reads the plugin's
    entities by key (`run.py:118-125`); **Calling for heat**'s key is `demand_count`
    (`sensor.py:1050`, as `mixing.py:230` reads it). `Run.vt_off_hold()` reads the hold in force
    (`run.py:127-140`).
20. **DB1 only looks** (`vt_dashboard.py:30-35`, `LOOKS_ONLY`, `run.py:1442`): it brings no state
    about. Its browser script opens each view once, collects what was mounted, and closes it
    (`vt_dashboard.mjs:131-187`); it reads no texts but "could not be shown". The runner compares
    itself, and the three `frontend/e2e/` modules DB1 loads, with the deployed commit
    (`lib.py:99-101`).
21. **In-process stand-ins.** The bench of `tests/integration/test_j4_hold.py` reports
    `["demand"]` during the hold (`:146-170`, `:160`); the fakes of `tests/test_j4_scenarios.py`
    do the same for `delay_hold`'s looks (`:789-793`). `page_checks.py` holds pure checks of what
    the page reads, tested against the plugin in-process by `tests/integration/test_j4_page.py`.
22. **The reason `demand` in other scenarios** is read only while VT calls: E2 and E5
    (`run.py:1211-1215`, `:2235`). Unchanged.
23. **The preview's `calling=none`** (the hold: no room calls, VT's helper off, the heat call on;
    `frontend/preview/index.html:36-37`) gives Control state `heating` with no `reasons` list and the
    text "rooms call for heat, water from the curve" (`:132-136`): the same contradiction. The
    preview hands out the plugin's real translations (`:856-863`); `frontend/e2e/now.mjs`
    reads them for the Heat call only (`pluginText`, `:456-466`).

### Assumed (not verified)

- The J4 session's notes, as reported (above).
- How soon, in the simulator, VT's helper goes off and **Calling for heat** goes to 0 once every
  room's setpoint is at 15 °C. V2 allows 420 s (fact 18).
- That the simulator's burner keeps burning for at least 20 s into the hold with every valve
  closed. V8 and V9 see it with the rooms calling, not with every valve closed.

## The rule

- **R1.** While VT's "off" is held — `follow_vt`'s hold of "off", not the hold through VT's
  delay — and `demand.wanted` is true, the heating reason is `vt_off_held`, not `demand`.
- **R2.** The hold through VT's activation delay keeps `activation_delay_held`. The two never
  stand together: a step is in one hold or the other (`:1287-1291`).
- **R3.** Everything else stays: when the hold applies, how long, what is written, the Heat call,
  **Gives no heat**, the journal's entries, and every other reason with its order.
- **R4.** The reason's text names no length: the hold in force stays in `vt_off_hold_s` beside it
  (W46-D2).

The reasons at a step, by what holds (the water path; the relay path the same without the water's
reasons):

| Case | VT's helper | Hold | Heating | Heat reason |
|---|---|---|---|---|
| VT calls | on | none | on | `demand` |
| VT's "off", burning, within the hold | off | of "off" | on | **`vt_off_held`** (was `demand`) |
| the same, a circuit of other automation asking | off | of "off" | on | **`vt_off_held`** (W46-D3) |
| VT waits its delay, the plugin heated | off | through the delay | on | `activation_delay_held` |
| the delay's hold over, VT's "off" still within its hold | off | of "off" | on | **`vt_off_held`** |
| past the hold, or a hold of 0 | off | none | off | `no_demand` |
| VT's "off" with the flame off, or hot water on | off | none | off | `no_demand` |
| the flame not known (no signal, unavailable, stale) | off | of "off", by time | on | **`vt_off_held`** |
| the clock set back during a hold | off | of "off", from that step | on | **`vt_off_held`** |
| VT's helper not known | unknown | none | off | `vt_decision_unknown` |
| "Stopped", or the outdoor cut-off holding | off | none | off | `no_demand` |
| the boiler's fault; control off; a stale link; recognition | any | none | as today | as today |

## Decisions

### W46-D1 Where the drawn texts are checked

**Settled: (a)**, on 2026-12-22 from published guidance, by the owner's rule (the literature
first); the owner may overrule it. H. Vocke, "The Practical Test Pyramid", martinfowler.com
(2018): "Push your tests as far down the test pyramid as you can"; end-to-end tests are
"notoriously flaky", "require a lot of maintenance and run pretty slowly"; "Make sure that the
higher-level test focuses on the part that the lower-level tests couldn't cover." What the page
draws from given states is covered by its unit and browser tests (W45). What only a real instance
can show is that the real plugin, VT and simulator produce those states: the data level.

- **(a) The data level in J4, the drawn texts in CI.** A new scenario V11 checks, at three moments,
  Control state's reasons, the Heat call, VT's helper, **Calling for heat** with its two lists, and
  `unknown_zones` — every reading the Overview's header and the drawing's words use. V8 and V9 also
  check the reason at their look in the hold. The drawn texts of the same three states are checked
  in CI's browser tests from the preview, in English and Polish. Cost: V11 about 15 to 25 minutes
  on the gateway instance, a few REST reads every 5 s; no browser on the J4 machine.
- **(b) Also the drawn texts in J4's real browser.** V11 starts `vt_dashboard.mjs` in a new mode
  that keeps the Overview and the dashboard's Overview open and reads their texts every few
  seconds, and judges them against the plugin's translations. Cost: Node and Chromium on the J4
  machine (as DB1), about 2 minutes more; the browser script grows a second mode; the runner reads
  two more repository files — `custom_components/vtherm_smart_boiler/frontend/translations/en.json`
  and `pl.json` —, which join the files compared with the deployed commit (`lib.py:99-101`,
  `tests/test_j4_source.py`) and the drift guard's list; the in-process stand-in browser of
  `tests/test_j4_dashboard.py` must learn the texts. The hold can be as short as 30 s; a view takes
  up to 45 s to be ready (`vt_dashboard.mjs:22`), so the view must be open before VT's "off", and a
  lag between Home Assistant and the page must be allowed for.

### W46-D2 The reason's name and text

**Settled**, from NUREG-0700 Rev. 3 (U.S. NRC, 2020), already in `literature.md`: 5.2-3 (p. 5-10)
"should not give false indications of plant status"; 9.1-5 (p. 9-6) the interface shows "the
current process being used … and reasoning processes"; 9.1-2 (p. 9-6) information "presented
hierarchically", the overall status at the top, details below. So the reason says what the plugin
does now and why — VT no longer asks, the plugin holds — and the length stays one level down, in
`vt_off_hold_s` (fact 9; texts take no values anyway).

| Key (`entity.sensor.control_state.state_attributes.reasons.state.`) | English | Polish |
|---|---|---|
| `vt_off_held` (new) | VT's central boiler stopped asking for heat: heating goes on for the hold of its "off" | Kocioł centralny VT przestał prosić o ciepło: grzanie trwa jeszcze przez przytrzymanie „wyłącz” z VT |

The code follows `activation_delay_held`; the English begins as `demand` and `no_demand` do, so
the three read alike. The Polish uses the guide's and the sensor's word for the hold,
"przytrzymanie" (`pl.json:1908-1913`). The docs writer may make the Polish plainer.

### W46-D3 A circuit of other automation asking during the hold

**Settled**: the hold's reason, by `_want_heat`'s order, as `activation_delay_held` does today
(fact 7). NUREG-0700 5.2-3: the hold is in force, so the reason is true; once it ends,
`circuit_asks` follows at the next step.

### W46-D4 The changelog's section

**Settled** by the house format (`CLAUDE.md`, "How a release is made", 1): **Diagnostics**. The
change is a new value of Control state's `reasons`, as the earlier Diagnostics items are changes
to attributes (`CHANGELOG.md`, 0.2.5's section). Nothing the plugin does changes.

## Steps

The coder works on the control path: Opus, not Sonnet. W46.1 and W46.2 go together; W46.3 runs
beside them from this plan.

- ✅ **W46.0 — the board row with the plan** (main session or docs writer): W46's row in "In work",
  English and Polish, and its line in `plan-0.3.md`, committed with this plan
  (`tests/test_docs.py` asks one board row for every plan).
- ✅ **W46.1 — core** (coder; test first):
  - `Reason.VT_OFF_HELD = "vt_off_held"`, after `ACTIVATION_DELAY_HELD`
    (`core/controller.py:332-334`), with a comment: I12.23, I26, W46.
  - `VtFollowed.off_held: bool = False`, set only in the hold of "off" (`:1290-1291`); its
    docstring.
  - `ControlState.vt_off_held: bool = False`, beside `vt_delay_held` (`:567-570`), set from
    `vt.off_held` at `:841-846`. Not stored: the hold itself starts afresh after a restart.
  - `_want_heat(..., held, off_held=False, *, cutoff)`: `ACTIVATION_DELAY_HELD if held else
    VT_OFF_HELD if off_held else DEMAND` (`:1359-1360`); both calls pass `state.vt_off_held`
    (`:1069-1071`, `:1213-1215`). Its docstring.
  - The module docstring (point 6 and the I23 paragraph, `:28-100`) and `follow_vt`'s name the
    reason. Nothing else changes.
- ✅ **W46.2 — the Home Assistant layer** (coder): the key `vt_off_held` in `translations/en.json`
  and `pl.json`, after `activation_delay_held` (`:1726`), the texts of W46-D2. `control.py`'s
  docstring that names `activation_delay_held` (`:103`) names the new reason beside it. No sensor,
  page or diagnostics code changes (facts 9-15).
- ✅ **W46.3 — the tests** (test writer), below, from this plan.
- ✅ **W46.4 — the preview** (main session: no writing role owns the file):
  `frontend/preview/index.html`, `calling=none` — Control state `heating` with
  `reasons: ["outdoor_sensor", "vt_off_held"]` and a `reasons_text` to match, in both languages;
  its note at `:36-37` says so. The other cases stay. The page is not rebuilt: no page source
  changes.
- ✅ **W46.5 — J4's runner** (main session), W46-D1 (a):
  - `devenv/j4/page_checks.py`: a pure `now_problems(phase: str, shown: Mapping[str, Any]) ->
    list[str]` — `phase` one of `calls`, `held`, `none` (any other: `ValueError`, a runner's
    fault, not a reading); `shown` the readings, by these keys:

    | Key | The reading |
    |---|---|
    | `helper` | VT's helper's state |
    | `state` | Control state's state |
    | `reasons` | Control state's `reasons` |
    | `unknown_zones` | Control state's `unknown_zones` |
    | `call_reason` | Control state's `call_reason` |
    | `called` | the Heat call's state |
    | `count` | **Calling for heat**'s state (`demand_count`, fact 19) |
    | `calling_zones`, `calling_circuits` | **Calling for heat**'s attributes |

    It returns what is wrong, in words naming the reading and what it showed, as the rest of that
    file does; an empty list where all is right. What each phase wants:

    | Phase | VT's helper | Control state | Reasons | Heat call | Calling for heat | Lists, `unknown_zones` |
    |---|---|---|---|---|---|---|
    | `calls` | `on` | `heating` | `demand`; no `vt_off_held` | `on` | a number above 0 | — |
    | `held` | `off` | `heating` | `vt_off_held`; no `demand`, no `activation_delay_held` | `on` | `0` | all three empty lists |
    | `none` | `off` | `idle` | `no_demand`; no `vt_off_held`, no `demand` | `off`, `call_reason` `no_demand` | `0` | all three empty lists |

    A reading missing, `unavailable`, `unknown`, not a list where a list is wanted, or not a
    finite number where a number is (a truth value is not one; a number's state may be a string,
    as Home Assistant gives it) is named as wrong.
  - `devenv/j4/vt_boiler.py`, a new **V11** ("Boiler now"'s three states, I26, W45, W46), on the
    gateway. Its looks are `NowLook(at, shown, flows)` — the runner's clock, `now_problems`'
    readings (read by `now_shown(r)`) and whether heat flows (`heat_flows`) — and its verdict is
    a pure `now_verdict(looks: Sequence[NowLook]) -> list[str]`, the problems in words, raising
    `NotRun` where the hold could not be judged:
    1. A look is judged unless it comes less than `SETTLE_S` (15 s) after the first look of the
       present run of looks showing VT's helper's state, where that run began with a change the
       looks saw — every change, a return to the first look's state included: the step that
       follows the helper's change may not have run yet (a control step comes at once after the
       change, and every 10 s), and a helper back on with `vt_off_held` still shown would fail
       falsely. The first run, from the first look, counts as settled. Measured by the runner's
       own looks, not Home Assistant's `last_changed`: the two machines' clocks may differ.
    2. Judged, VT's helper `on`: wrong where the reasons hold `vt_off_held`.
    3. Judged, VT's helper not `on`, Control state `heating`, no `activation_delay_held` (not
       through VT's delay) — a look of the hold: wrong where the reasons lack `vt_off_held` or
       hold `demand` (the fault J4 saw).
    4. Judged, Control state `idle`: wrong where the reasons hold `vt_off_held` or `demand`.
    5. The first look passes `now_problems("calls", …)`.
    6. No judged look of the hold with heat flowing (`flows` not `False`): the problems above
       where there are any; else `NotRun`, saying why (VT's helper never off, or heat stopped
       flowing first — I26.1 ends the hold —, with the last look's flow and setpoint).
    7. Else at least one judged look of the hold with heat flowing passes
       `now_problems("held", …)` in full; where none does, the last one's problems.
    8. The last look is judged and passes `now_problems("none", …)`.

    V11 itself: rooms calling, control on; heating on VT's call with the burner burning
    (`heats_and_burns`, `BURN_S`); the hold in force read (`Run.vt_off_hold`) — under 20 s (a
    hold on its way to none, which moves at most 30 s a day, or none: 0 s): `NotRun`, said why. Then the first look;
    every room satisfied (`rooms(calling=False)`); a look every `LOOK_S` until Control state has
    been `idle` for `SETTLE_S`, or `hold + 420 s + SETTLE_S` pass; each problem of the verdict a
    failed check, none a passed one naming how many looks of the hold were judged. Put back:
    control off, the rooms as before (`r.zones()`). Registered with the others (`:1091`).
  - V8 and V9: at their look `held` (10 s into the hold), the reasons hold `vt_off_held` and not
    `demand`. One check each; nothing else changes.
- ✅ **W46.6 — J4's tests** (test writer), below.
- ✅ **W46.7 — the critique** (code critic), its fixes.
- ✅ **W46.8 — the documents** (docs writer, docs critic), below.
- ✅ **W46.9 — the small local tests once, then one pull request into `qas`** (main session):
  `ruff check .`, `ruff format --check .`, `mypy`; `tests/core`; the touched tests and those that
  import `core.controller`, `core.journal`, `core.boiler_call`; `tests/test_translations.py`,
  `tests/test_settings_texts.py`, `tests/integration/test_e2e_fixtures.py`;
  `tests/test_vt_boundary.py` (a plugin module changed); the J4 tests below; `controller.py` at
  its floor (95 % with branches); the page's tests and the browser tests of `now.mjs` (the
  preview changed); `tests/test_docs.py`. No new file is read by the runner, so the drift guard
  needs no run (under (b) it would).

## Tests

Each asserts the outcome at control's level: the command written (heating on or off, the
setpoint), the mode, the Heat call, and the reasons. "Unchanged" means the same command as the
same steps give without W46: the reason is the only difference.

**Positive** (`tests/core/test_controller.py`, beside the I12.23 tests at `:3543-3690`; relay
cases in the same file):

- VT's "off" held, the rooms calling and with no room calling: every step of the hold `HEATING`,
  `vt_off_held` in the reasons, `demand` not; the command unchanged (heating on, the same
  setpoint); the step after the hold `IDLE` with `no_demand`.
- VT's "on" back within the hold: `demand` at once, `vt_off_held` gone.
- A drop at a cycle's boundary held, then VT's wait (I23): `vt_off_held` before the wait is seen,
  `activation_delay_held` through it, never both at one step; the delay's hold over with VT's
  "off" still within its hold: `vt_off_held` again.
- The end of the recognition period with heating kept, then VT's "off": `vt_off_held` from the
  period's end.
- The relay path: the same three cases; the relay's command unchanged.
- Fallback mode (no outdoor temperature): `FALLBACK`, `outdoor_unknown` and `vt_off_held`.
- A circuit of other automation asking during the hold: `vt_off_held` (W46-D3); past the hold,
  `circuit_asks`, heating still on.
- `tests/core/test_boiler_call.py`: `HEATING` with `vt_off_held` is called, no reason; "Gives no
  heat" off with heat given, on with hot water, as with `demand`.

**Negative, at every input of the reason:**

- **VT's helper**: not known (`None`) during a hold — `vt_decision_unknown`, no `vt_off_held`,
  no heating "on" written; on — never `vt_off_held`.
- **The flame**: off at VT's "off" — no hold, `no_demand`, heating off at once; going out during a
  hold — `no_demand` at that step; not known (`None`) — held by time, `vt_off_held`.
- **Hot water**: on at VT's "off", or starting during a hold — no `vt_off_held`, heating off;
  not known (`None`) counts as none — held, `vt_off_held`.
- **The clock set back** during a hold: the hold counts from that step, `vt_off_held` there; the
  hold ends the hold in force after it.
- **The hold in force**: 0 — no hold, `no_demand` at once; exactly at its end (`now - off_since ==
  hold`) — not held, `no_demand`; 180 — held to 179 s; above 180 — held only 180 s; NaN,
  infinity, a truth value, a string — the default 120 s; negative — 0, no hold.
- **What ends a hold** (each with no `vt_off_held` and no heating "on" written): the boiler's fault
  (`boiler_fault`), control switched off, a stale link, "Stopped", the outdoor cut-off holding
  (`no_demand` with VT's helper off), every room unknown (`zones_unknown`), the recognition period
  (`zones_recognition`).
- **Mixed-up**: never `vt_off_held` and `demand` together; never `vt_off_held` and
  `activation_delay_held` together; never `vt_off_held` with mode `IDLE`.
- **A restart during a hold**: a new `ControlState` (the hold is not stored, fact 1) with VT's
  helper off and the burner burning — no hold, no `vt_off_held`, `no_demand`, heating off as
  today; with VT's helper on — `demand`. Nothing is written that the same steps without W46 do
  not write.
- Existing tests that assert `demand` assert it while VT calls and stay (fact 15's search); one
  found to assert it at a step of the hold changes, naming W46.

**The Home Assistant layer** (`tests/integration/test_control.py`, beside the hold's tests at
`:1428-1560`):

- During a hold: Control state `heating`, `reasons` with `vt_off_held`, `reasons_text` in English;
  with Home Assistant in Polish, the Polish text. The Heat call on; **Gives no heat** off.
- The journal: no new entry kind; a water entry during the hold carries `vt_off_held`; no
  `delay_hold` entry for it.
- The diagnostics download: `control.status.reasons` holds `vt_off_held`.
- `tests/test_translations.py` already fails where a language lacks the key (fact 10); no new
  test there.

**The page** (`frontend/src/live.test.ts`, `overview.test.ts`):

- The Overview's detail with `reasons: ["outdoor_sensor", "vt_off_held"]`: the plugin's own text
  for `vt_off_held` in English and Polish, from the plugin's real translations; not `demand`'s.
- A code with no text (the plugin's texts not loaded, a language without it, a newer version's
  code): the detail falls back to `reasons_text`; where that is missing, `null`, a number or a
  list, no detail. Never the raw code, `undefined` or a key.
- The drawing does not read the reasons: with `vt_off_held`, `demand` or none, B1's words are as
  W45 says.
- No service is called in any case.

**Browser** (`frontend/e2e/now.mjs`, run by `page.mjs`, at 1280 and 390 px, both languages):
`now-no-call` (`&calling=none`) also asserts the Overview's status shows the plugin's text for
`vt_off_held` and not `demand`'s, beside **burning · no room calls**. The reasons' texts are read
from `entity.sensor.control_state.state_attributes.reasons.state` of the plugin's translations (a
helper beside `pluginText`). In the VTherm Dashboard (`dashboard.mjs`) "Boiler now" shows no
reasons: only its words are asserted, as today.

**J4's tests** (test writer):

- `tests/test_j4_scenarios.py`: `now_problems` for each phase — the right readings pass; each
  reading wrong (`demand` in `held`, `vt_off_held` in `calls` or `none`, the Heat call off in
  `held`, **Calling for heat** `1`, `unavailable`, `unknown` or no number, a list missing or not a
  list, a room in `unknown_zones`, VT's helper `unavailable`) gives its words. `now_verdict`,
  rule by rule (W46.5): a look of the hold with `demand`, or without `vt_off_held`, fails; a look
  with VT's helper on and `vt_off_held` fails; an idle look with either fails; a look within
  `SETTLE_S` of the helper's change, as the looks saw it, is not judged — with `demand` there it
  still passes, at `SETTLE_S` exactly it is judged —; the first run of looks counts as settled;
  no look of the hold with heat flowing — `NotRun` where nothing else is wrong, the problems
  where something is; no look of the hold passing `held` in full fails, one passing is enough;
  the last look not idle, or not passing `none`, fails; an empty list of looks is `NotRun`. V11
  with a hold in force under 20 s is `NotRun`. The fakes of `delay_hold` (`:789-793`) report `vt_off_held` before VT's wait.
- `tests/integration/test_j4_hold.py`: the bench reports `vt_off_held` in the hold of "off"
  (`:160`), and shows **Calling for heat** and its lists. V11 passes on it; V8, V9 and V11 fail on
  a bench that reports `demand` in the hold (the plugin before W46), and V11 on one that keeps
  **Calling for heat** above 0. V6, R19 and V7 still pass.
- `tests/integration/test_j4_page.py`: `now_problems` against the real plugin in-process, in the
  three states, passes; and finds `demand` where the hold's reason is forced back to it.
- `tests/test_j4_config.py`: `run.SCENARIOS["V11"] is vt_boiler.V11`.

## J4

- **V11** (new, gateway) brings the three states about and checks them (W46.5).
- **V8 and V9** (gateway) bring the hold about with the rooms calling; each gets one check of the
  reason.
- **V6 and R19** bring the new reason about in their looks before VT's wait (`delay_hold`); their
  checks are unchanged — named to repeat, as their looks now carry it.
- **R1** (relay) brings the hold about with every room satisfied; it judges the relay only.
- **E2 and E5** read `demand` only while VT calls (fact 22): not affected.
- DB1 is not named: no page source changes, and it brings no state about (fact 20).

## The documents (English and Polish alike)

- **User guide**, 4.3 "When heating goes on and off", **The hold** (`user-guide.md:467-483`): while
  it holds, **Control state** shows the reason `vt_off_held`, **Heat call** stays on, and the
  Overview's status says so beside the drawing's **burning · no room calls**. 4.6 (`:942`) keeps
  `activation_delay_held`; one sentence says the two never stand together. 4.12, **burning · no
  room calls** (`:1812-1816`): during the hold after VT's "off" the status says why the burner
  still burns.
- **Scope** §7, "How control decides" (`scope.md:952-955`): the reason, as the I23 paragraph names
  `activation_delay_held` (`:995-997`).
- **Technical description**, the controller (`technical.md:407-421`): each hold's reason, and that
  the reason does not decide the command.
- **Diagnostics**: no document changes — the download holds the reasons as it did (fact 15).
- **Test environment** (`test-environment.md`, §5): V11's paragraph after V10's; V8's and V9's
  paragraphs (`:789-803`) say they also check the reason.
- **`literature.md`**: NUREG-0700's row adds 5.2-3, 9.1-2 and 9.1-5 for W46-D2 and W46-D3; Vocke
  (2018) for W46-D1, with what is taken from it.
- **The board** (`docs/en/development/plan.md`, its Polish twin): W46's row (W46.0; on to "Done —
  Next release" once built), and the **W42** row (`plan.md:78`, `docs/pl/development/plan.md:78`):
  in place of "once" / „jeden raz”, the issue stays until the user confirms it, and comes back
  after a restart only where it was lost (PR #583, merged as bbc1b24a; `CHANGELOG.md:55-57`).
- **`plan-0.3.md`**: W46 in "The next release" and a group of its own, I, "J4's notes on `qas`
  4d5c1657".
- **The changelog**, `[Unreleased]`, a new **Diagnostics** section (W46-D4):

  > **Control state**: while the plugin keeps heating for the hold after VT's central boiler
  > stops asking for heat (30 to 180 s, as worked out from your installation), its reasons say
  > `vt_off_held`, "VT's central boiler stopped asking for heat: heating goes on for the hold of
  > its "off"". Before, they said `demand`, "VT's central boiler asks for heat", while VT no
  > longer asked and the drawing beside said **burning · no room calls**. The hold, its length in
  > `vt_off_hold_s`, and what is written to the boiler are unchanged.

## Out of scope

- The hold itself: when, how long, what it writes (I12.23, I26).
- A journal entry for the hold: VT's helper goes off up to some 96 times a day (fact 16), so it
  would crowd the journal; the existing entries carry the reason.
- The time left in the hold, or a new attribute for it: `vt_off_hold_s` shows the length
  (W46-D2).
- Reasons in "Boiler now"'s widget (fact 12), and any change to the drawing or its words.
- The drawn texts in J4's real browser (W46-D1 (b)), unless the owner chooses it.
- Old journal entries and history: they keep `demand`.

## The critique

The plan critic's findings of 2026-12-22, each checked in the code by the main session (the
critic's read was cut short, so none was taken on its word):

- **The relay path** (F1): there is no `relay.py`; the relay's heating goes through the same
  `_want_heat` (`core/controller.py:1213-1221`, fact 3). Covered by W46.1's two calls.
- **A restart during a hold** (F2): `ControlState` is not stored (`core/controller.py:563-566`),
  so a restart starts with no hold. A negative test added (Tests, "A restart during a hold").
- **Every reader of the reason** (F3): the table under fact 15. The analyses read the rooms'
  demand in percent, not the reason: a held burn is counted once, as today.
- **Existing tests** (F4): searched, listed under fact 15; none asserts `demand` at a step of the
  hold of VT's "off".
- **Can V11 bring the state about** (F5): every room satisfied (`rooms(calling=False)`), as V2 and
  R1 do; where heat stops flowing before a look can judge the hold, or the hold in force is under
  20 s, V11 raises `NotRun`, a result of its own (`run.py:1619`), never a pass. A look within
  `SETTLE_S` of VT's helper's change, as the runner saw it, is not judged (W46.5), so the step's
  lag is not taken for the fault.
- **J4's naming** (F7): `delay_hold` is called by V6 (`vt_boiler.py:536`) and R19
  (`paths.py:718`); it does not change. They are named because their looks now carry the new
  reason; V8, V9 and V11 because their code changes; R1 because it brings the hold about. DB1 is
  not named: `now_problems` is a new function in `page_checks.py`, and nothing DB1 runs changes.
- **Already in the plan** (F6, F8, F9, F10, F11): NUREG-0700's sections are cited (W46-D2,
  W46-D3); the page's fallback for a code with no text, VT's "on" ending the hold at once, and the
  hold's end at its exact time are tested; every document is listed, `pl.json` with them; the
  command is asserted unchanged; nothing beyond the request is built. The changelog's section
  stays **Diagnostics** (W46-D4): the item tells of a diagnostic attribute's value.
- **Old journal entries** (F12): kept as they are (Out of scope), the cautious default; no source
  asks for history to be rewritten.
