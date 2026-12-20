# Plan 0.2, step I19 — Wrong, missing and mixed-up input, everywhere

Status: history — kept as it was written, in English only; only the ✅ of a finished step is still
added. Where it stands: [the board](../plan.md). The current documents:
[the documentation map](../../README.md).

**Release (the owner, 2026-12-08).** 0.2.3-beta.6 is `qas` 7a25dcf with the version, then `dev`'s newest work at the owner's word (#417 the lanes' bars, #418 CI, #419 the J4 report, #421 I21): I19, I20, I21, the plugin in the VTherm Dashboard and its look, the boiler's data for AI assistants, VT's "Stopped" ending heating at once, the tests on VT 12.0.0 and SmartPI 1.0.2, with J4 on 7a25dcf (the testing session's codes t to x) and the run on that `qas`.

## Where this comes from

The owner asked the testing session (2026-12-05) whether the automated tests cover how the plugin
behaves when its input is wrong, missing or mixed up — a device file with bad, missing or
mixed-up data, for example — and said: "ten typ testów chciałbym wszędzie" (this kind of test,
everywhere). The testing session reviewed the suite at `qas` 69ece67, read-only, and handed the
coding session a list with file:line evidence:

- `/home/ai/projects/ha-testbed/results/vtherm_smart_boiler/2026-12-05-prompt-negative-tests.md`;
- `/home/ai/projects/ha-testbed/results/vtherm_smart_boiler/69ece67/negative-tests/` (its analysis
  and four area reports).

**Its verdict.** Missing data (unavailable, removed, empty, unreadable) is tested well everywhere.
Wrong data is tested well where it is parsed, less where it reaches control. Mixed-up data is the
weak spot, and in places the code does not handle the case at all.

**Checked by the coding session (2026-12-06)** against `dev` 8195c83, the same code as `qas`
69ece67. Of the nine places where the code itself was said to need a change:

- **Confirmed:** 1, 2, 3, 4, 8 and 9 (numbered as in the list).
- **Partly:**
  - 5: the flow sensor as the read-back is already refused; another entity the options name is not.
  - 6: latent; no shipped file has such a route.
  - 7: learned values out of range are already rejected.

The notes: `research/2026-12-06-negative-tests-check.md`.

The owner, 2026-12-06: "pisz plan" (write the plan), then "zgoda" (agreed) to the plan, the
thresholds (2 h for a hot-water signal stuck on; VT's own safety delay for a frozen room; 24 h for
a circuit request stuck on, a warning only), the plausibility warnings (I19.11) and the negative
J4 scenario (I19.12).

## The rule (I19.1)

Every place data enters the plugin has negative tests. The places:

- device files;
- the setup and options forms;
- stored options and the plugin's stores;
- entity readings and MQTT payloads;
- VT's data;
- the services;
- the page's WebSocket commands, and the page.

Each place gets at least one test for each family:

- **wrong** — a wrong type, range or unit, NaN or infinity;
- **missing** — absent, unavailable, empty or stale;
- **mixed up** — swapped, duplicated or contradictory.

Where control is involved, the test asserts the outcome at control's level:

- nothing wrong is written to the boiler;
- a blocker or a hand-back where one is needed;
- a clear message;
- no crash.

The rule goes into `CLAUDE.md`'s working rules and the test layers of the development plan
(`docs/en/development/plan.md`, "Test environment", EN and PL). New code follows it from then on.

## Steps

The plugin's changes come first, ranked by their risk at the boiler. Each step is one pull request
to `dev`, starts with a test that fails on the code before it, and names its "J4 impact" from the
runner's code.

| Step | What | Proof |
|---|---|---|
| **I19.1** ✅ | The rule above: `CLAUDE.md` and the development plan's test layers (EN, PL) | — |
| **I19.2** ✅ | **A heating target or heating switch that is the hot-water setpoint control.** Today the clash is checked only when the hot-water panel is saved (`config_flow.py` `hot_water_control_error`). Control would write heating water into the hot-water setpoint, and "heat now" would raise an entity control writes. The same check goes into the control entity step, and a blocker into `config_blockers` for stored options | both orders of the forms are refused; stored options give the blocker, control writes nothing to hot water |
| **I19.3** ✅ | **A hot-water signal stuck "on"** (e.g. "hot water enabled" picked for "hot water active"): read as an endless draw — the guards judge nothing, another controller is never caught, the correction freezes. After **2 h** on without a break, it no longer counts as a draw for the guards and the correction, with a warning naming the signal. Why 2 h: a full charge of a 200 l tank from 10 to 55 °C takes about 10.5 kWh, about 30 min at 20 kW (200 × 45 × 1.163 Wh); 2 h is four times that. Also heating-active stuck "off" | a stuck signal: the guards judge again after 2 h, another controller is caught, the warning shows; a real long charge under 2 h is untouched |
| **I19.4** ✅ | **MQTT report times read the payload.** An empty or unparsable message no longer counts as a report. On a JSON topic (EMS-ESP's `boiler_data`), a signal counts only where the message holds its field. Each signal's field goes into the device file's `listen` — a format addition, checked, its names from EMS-ESP's documentation in `research/`. A message without the field leaves the signal's age running, so a frozen value goes stale and the hand-back for stale data comes | empty, truncated and field-less messages; a topic that stops: stale, writes stop, the hand-back after its time |
| **I19.5** ✅ | **A room thermometer frozen but available.** It is trusted today with no age check of its own: VT's safety mode catches only switch-type thermostats above their minimum demand (VT 10.6.5 `feature_safety_manager.py`). A room whose last measurement (`temperature_at`, read already) is older than **VT's own safety delay for that thermostat** (the user's own setting, from its `entry_infos`) gets a warning naming it; it still counts everywhere (the owner's choice of 2026-12-06: a warning only — a flat reading may be a saturated room). **A circuit request stuck "on":** a warning after **24 h** on, control unchanged | a quiet room's warning after its delay, the room still counting; the request's warning after 24 h |
| **I19.6** ✅ | **A setpoint read-back that is another entity the options name** (a circuit's flow or need entity, the weather): not refused today, and a hand-back can show "confirmed" when it was not. A blocker. The flow sensor itself is refused already | each named entity as the read-back gives the blocker |
| **I19.7** ✅ | **The options form saved over a change made meanwhile.** It saves the copy it took when opened, so a rename the plugin followed, a repair or the page's own save made meanwhile is undone. At save, where the stored options differ from those it opened with, the form stops: "the settings changed meanwhile — open them again"; nothing is saved | each of the three, then a save: refused, the change kept |
| **I19.8** ✅ | **Device files:** a failed read is kept for the run (a later use no longer lifts a running entry's blocker with stand-in values), the cache is set only after its issues are raised, and the mechanism check runs on every route whose transport writes, not only on routes that control | a failed then a good read: still monitoring; a monitor-only gateway route with another device's hand-back: refused |
| **I19.9** ✅ | **Stores with impossible values:** at load, days dated in the future, ending before they start, or holding non-finite or negative values are dropped, and a heat-now time more than a day ahead is dropped (a clock that jumped ahead and came back no longer refuses "heat now" until then); the rest of the store is kept | each impossible value dropped, the others kept; control still writes |
| **I19.10** ✅ | **Tests only** where the code is right but nothing pins it — the testing session's list §3. 1. Each signal's plausible range at both bounds, outdoor first; at control's level, an outdoor 80 °C never gives a warm curve. 2. A curve saved from the page with NaN or infinity: refused with a clear error, the options unchanged, no flow left open. 3. A main store with a broken day, or "daily" not a mapping: the entry loads, the other days are kept, control still writes; likewise the other corrupt-store tests assert that control still writes. 4. The device folder empty or half emptied: pin whether a repair is raised. 5. A setpoint target that does not exist yet: refused at the form or blocked at switch-on. 6. The connection changed while control holds the boiler, end to end. 7. The device files' schema shapes and words in one batch; the same key twice; a known field in the wrong layer; a whole layer missing. 8. The simulator refuses what the plugin's schema refuses. 9. The control rig fed "unknown", "abc", "", a flow of 150 or −50 °C and a non-temperature unit, through a refresh and a control step: no crash. 10. A control store from a newer version; the whole migration chain from minor 1 with every section malformed; a held boiler at upgrade time. 11. Services with wrong or missing arguments; "heat now" for an entry not loaded. 12. The page given an answer missing a field shows an error, not a broken tab | each a test; any that fails is a finding, fixed in its own step |
| **I19.11** ✅ | **Plausibility warnings** (no change to control). Flow and return swapped: the return above the flow for a long time while the burner burns. An indoor sensor picked as outdoor without a weather entity: the outdoor following a room's temperature. Each gives a warning naming the entities; the thresholds are decided at the step, on published evidence | the warnings on swapped and indoor sensors; none on a healthy installation |
| **I19.12** ✅ | **A negative J4 scenario for device files**. On the gateway instance with control on, a broken device file deployed: the repair issue, monitoring only, the boiler handed back; the good file back after a reload. The runner's code and its in-process test only; the user starts the run | its in-process test |
| **I19.13** ✅ | The user guide (EN, PL) for what a user sees: the new blockers, warnings and refusals; the changelog under `[Unreleased]` | — |

## Order

1. I19.1.
2. I19.2 to I19.9, by risk.
3. I19.10.
4. I19.11 and I19.12.
5. I19.13 along the way.

One pull request at a time. The J4 run on `qas` 69ece67 started by the user is not held up by
this: its findings come first if they need a fix.
