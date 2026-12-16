[Polska wersja](../../../pl/testing/reports/unreleased.md)

# Test report — unreleased (after 0.2.4)

Status: current.

The runs since the release 0.2.4. 0.2.4 holds 0.2.3's code, whose report, with every run before
it — J4 on the test Home Assistant from 2026-10-08 to the codes aj, ak and al of 2026-12-13, the
automated tests and the findings —, is [`0.2.3.md`](0.2.3.md); 0.2.4's own is
[`0.2.4.md`](0.2.4.md). The plain-language reports of these runs are
[`2026-12-16-test-report.md`](2026-12-16-test-report.md) (code am) and
[`2026-12-16-an-test-report.md`](2026-12-16-an-test-report.md) (code an).

## 1. Version and code

| Code | Commit | What it is | Tested |
|---|---|---|---|
| am | `qas` 67dc3dee | 0.2.4 (46c428c) + #501 (the release script's naming, plan 0.3, the README's Marketplace button: no package change) + #517, merged 2026-12-16 13:28:43 UTC, 28 checks passed: #503 the tests on VT 12.1.1 and SmartPI 1.1.3 and J4's V10, #510 docs and hot-water example automations, #511 the heating curve on the usual axes and "experimental" gone from control, #512 "Boiler now" drawn as the boiler is and Diagnostics' `calling_emitters`, #513 a settings save that keeps control on a route that lapses by itself, #514 the modulation cap's release removed and its one-time warning, #515 the review's fixes; #504 to #509 and #516 plans, rules and CI only | 2026-12-16, 13:53–17:42 UTC |
| an | `qas` 46eb16c2 | 67dc3dee's plugin, unchanged (`custom_components/` and `frontend/` the same) + #520, merged 2026-12-16 20:07:53 UTC, 28 checks passed: #518 the plan for 0.2.6 (docs only), #519 the J4 runner's fixes after code am — S3 without the floor's circuit, a new S4 (a held valve still hands back at a save), R18 on VT's 120-s delay on the relay sharing V3's steps (`delay_start`), V6 and R19 saying where VT's delay was held, the base check refusing a stand-alone or entity instance without its floor's circuit —, code am's report and the README's pictures | 2026-12-16, 20:09–20:26 UTC |

The manifest still reads 0.2.4; the commit is what was tested. Code an changes nothing in the plugin —
only the J4 runner and its tests, the docs and the README's pictures —, so the instances kept
67dc3dee's plugin files (no deploy) and the runner ran from a 46eb16c2 checkout.

## 2. Environment

| Part | Version |
|---|---|
| Home Assistant | 2026.12.1 (the plugin's oldest supported: 2026.11.0, `hacs.json`) |
| Versatile Thermostat | 12.1.1 (tag `12.1.1`, b81c03f), up from 12.0.0 |
| SmartPI | 1.1.3 (tag `1.1.3`, 18ae93e), up from 1.0.2 |
| VTherm Dashboard | 0.4.0 (its release ZIP, digest checked), up from 0.3.1 |
| `vtherm_api` | 0.14.1 (VT 12.1.1 and SmartPI 1.1.3 ask for 0.14.1 or later) |
| Python | 3.14.10 (Home Assistant's image) |

VT and SmartPI were raised first on all eight instances, in place, the plugin still 0.2.4, every
instance's storage and recorder copied before (13:35–13:46 UTC): all eight came up with the plugin's
log clean, no blocker, control as it was. VT's own warnings at its start (the power manager "not fully
configured" for each zone, Home Assistant's deprecated alias `UNDEFINED` used by VT) are VT's and
not followed here. Then 67dc3dee with the Dashboard 0.4.0 on all eight (13:53–14:05 UTC):
instances 1, 4, 5, 6, 7 and 8 updated in place, their storage and recorder copied before;
instance 2 set up anew as a gateway and instance 3 as a relay (they were the starts pair, unused
since 2026-12-12); every container made anew (on five instances its own log had stopped
answering `docker logs --since` since the host's stop of 2026-12-10). The runner's base did not
move since 0.2.4 (`devenv/j4/options.py`, `base.py`, `setup_instance.py` and the role files are the
same), so no base was walked again in place. No ERROR or CRITICAL line in any instance's log since
the 67dc3dee deploy (read at 15:25 UTC).

Code an: no deploy, so the versions of code am; before its runs, at 20:09 UTC, the `.storage` of
instances 1, 3, 7 and 8 was copied inside each instance (28 or 29 files each).

## 3. Automated tests

On #517 itself: 28 checks passed — the tests on the oldest supported and the supported Home
Assistant (core and four parts each), the early warnings against the newest Versatile Thermostat
and SmartPI, the newest `vtherm_api` and the newest VTherm Dashboard SDK, the Boiler page and its
tests in a browser, hassfest and the HACS check. #517's description gives the local counts before
each of #511 to #515 — the core tests 3825, the others 7114, vitest 1433, `ruff`, `mypy`, the
page's `npm run check` —; not re-run here.

On #520: 28 checks passed, the same set. #520's description gives #519's local counts before its
merge — the core tests 3825, the others 7302, `ruff`, `mypy` —; not re-run here.

## 4. J4 in the test Home Assistant

### 4.1 `qas` 67dc3dee: VT 12.1.1 and SmartPI 1.1.3, the save that keeps control, the cap's release removed, the curve and "Boiler now" (code am, 2026-12-16)

Narrowed to the changes: the scenarios #517's "J4 impact" names, plus DB1 on every instance a
scenario ran on, and the changed pages looked at by hand in a real browser. Everything else did
not change since it last passed (codes aj to al, and 0.2.4).

| ID | Instance | Time (UTC) | Result | What it showed |
|---|---|---|---|---|
| B7 | 1 (gateway with an OpenTherm thermostat, in place) | 13:55–13:59 | pass | a curve saved 0.02 steeper with control on: the override held, no hand-back; the plugin's log "Control carried through the settings save" and "… is taken up" at both saves, 13:56:59 and 13:58:30 (#513) |
| B1 | 1 | 13:59–14:01 | pass | a manual reload still hands back; control resumes as it was |
| B5 | 1 | 14:01–14:28 | pass | three reloads leave one loop (20 commands in 5 min before and after); the history read from its copy; days and burns kept |
| B2 | 1 | 14:28–14:33 | pass | disabling hands back (`setpoint 20`, `CH on`, `setpoint 0`), no loop left; journal `handed_back`, `stopped`, `started`, `took_over` |
| B3 | 1 | 14:33–14:36 | pass | a clean restart; no named check failed, no warning |
| B6 | 1 | 14:36–14:39 | pass | Home Assistant killed: up again in 7 s, control on and the override held; journal `started`, `took_over` (no hand-back after a kill); the history read from its copy, days and burns kept |
| Y1 | 1 | 14:39–14:43 | pass | from beta.1's store with a cap in force (#514, #515): no cap warning left before the start; migrated to minor 34; the owed hand-back first; no modulation command at all; the one-time warning `modulation_cap_not_released` with the gateway's text; control blocked by the underfloor question until it is answered, then it takes the boiler |
| Y2 | 1 | 14:43–14:46 | pass | from beta.2's store: no cap warning, shown or ignored; the hot-water leftovers left alone; control takes the boiler |
| V10 | 1 | 14:46–14:53 | pass | VT 12.1.1 cancels its activation delay when its threshold is raised into it: up to 30 s past the first delay's end (150 s after it began) VT's helper still off and the plugin not heating; the threshold put back, a fresh delay of 120 s, then the boiler heats at once |
| V3 | 1 | 14:53–14:58 | pass | VT's 120-s delay: shown as `activation_delay`, no "gives no heat", heating 120 s later |
| V6 | 1 | 14:58–15:04 | pass | VT's "off" and its delay while the burner burns: heating at 30 of 30 looks, "Heat call" on, no CH off to the boiler, journal `delay_hold` |
| V2 | 1 | 15:04–15:05 | pass | "gives no heat" with `vt_not_calling` under VT's threshold, VT's helper off; off again once VT calls |
| E5 | 1 | 15:05–15:08 | pass | VT's "Stopped" with the burner burning: the gateway's CH enable off 0.0 s after, control idle 2.0 s after, off for the next 30 s; no hand-back, no frost issue |
| DB1 | 1 | 15:08–15:10 | pass | the plugin in the VTherm Dashboard 0.4.0 |
| L1 | 2 (gateway, set up anew) | 13:59–17:30 | pass | 3.5 h at −2 °C with VT's zones pulsing, the bedroom on SmartPI 1.1.3, the bath and the living room on TPI: the setpoint 44.4 °C throughout and kept alive (the longest gap 32 s); heating as VT's demand at every write, VT's demand changing 24 times and heating 4 times, never behind it over 90 s past the hold of 120 s; no burner start while VT's "off" was held; no guard alarm, nothing latched, hot water never touched; no room too warm; the living room and the bath 1.1 and 1.3 K short (the default curve, the comfort correction off), told as `room_not_warming` after 3.2 h, each cause as the rooms named with it; the hand-back `setpoint 20`, `CH on`, `setpoint 0` |
| DB1 | 2 | 17:40–17:42 | pass | |
| R19 | 3 (relay, set up anew) | 14:01–14:12 | pass | VT's "off" and its 120-s delay while the relay heats: on at every look, "Heat call" on, no "off" to the relay, journal `call_on`, `delay_hold` |
| R18 | 3 | 14:12–14:13 | not run | the runner stops it at once: "the plugin has no activation delay of its own since I12.8" (L58) |
| DB1 | 3 | 14:13–14:15 | pass | |
| N12 | 7 (entity, in place) | 13:58–14:01 | pass | a curve saved on a held entity still hands back: `setpoint 0` sent; journal `settings`, `handed_back`, `stopped`, `started`, `took_over` — no `kept_at_save` (#513's other side) |
| DB1 | 7 | 14:01–14:03 | pass | |
| S3 | 8 (stand-alone, in place) | 13:57–14:02 | **fail** | the save handed back: the plugin's log "The settings save hands the boiler back (mixing_holding)" at both saves, 14:00:23 and 14:01:53; journal `settings`, `handed_back`, `stopped`, `started`, `took_over`. The stand-alone instance's circuit "Floor" behind a mixing valve held its drive, and a held mixing valve is not carried, by design (`plan-0.2.5-i23-5.md`). The runner's precondition, not the plugin: L57, and the run by hand below. The journal's `alarm_off` and `alarm_on` are instance 8's standing "unstable ignition" (on since before 2026-12-15 12:00 UTC), set again at each reload |
| S1 | 8 | 14:02–14:03 | pass | the stand-alone gateway's hand-back stops heating |
| DB1 | 8 | 14:04–14:06 | pass | |

**S3 by hand on instance 8 without the floor's circuit** (14:07–14:16 UTC): the instance's storage
copied; the circuit "Floor" removed through the options (the runner's base check then passed);
S3's own body run; the storage put back after (the circuits main and "Floor" again, control off,
the log clean). Pass: the boiler heated under control after 196 s; the override held at 90 of 90
polls through 90 s after the save; no `setpoint 0` (the final keep-alive 39.9, then 40.3 again
from the new run); journal `settings`, `kept_at_save`, `stopped`, `started`, `took_over`; control
still heating. The stand-alone gateway's carry works where nothing else refuses it.

**By hand in a real browser** (headless Chromium, Polish, 1280 px; no console, page or drawn error
in any view):

- #511: on instance 4, our page's Overview, Burner, Analyses and Status and alarms, and the VTherm
  Dashboard 0.4.0's overview, our tab and our settings: the curve with colder on the left and the
  water going up; no "experimental" text anywhere. The control entity is named "Control"
  ("Sterowanie") on all eight; its id stays the old one where the instance was updated in place (1
  and 4 to 8: `…_sterowanie_eksperymentalne`) and is the new one where it was set up anew (2 and 3:
  `…_sterowanie`), as #511 says; its attribute `experimental` is gone on all eight (read through
  the API at 15:26 UTC).
- #512: "Boiler now" on 4 with the flame out and the simulator's pump running: the pipes grey (water
  not heated), the pump green and the water's dashes moving. The "rooms calling" sensor's
  `calling_emitters` at 15:26 UTC: `{"main": ["radiator"]}` on 1 with one room calling,
  `{"main": ["radiator"], "circuit_2": ["floor"]}` on 5 with three, `{}` where none calls.
- #514: no `modulation_cap_state` on any of the eight; at 15:26 UTC the plugin's only repair issues
  on all eight are its `zone_cycle_short` ones — no cap warning, Y1's own raised and cleared.
- #515: on 4's Overview a moment picked on the "last 24 h" slider (its start, 16:11 the day before,
  then 18:35, the page's time, UTC+1): the hero reads "odtwarzanie · 16:11" (replay) and the
  control row "a moment from the past: nothing can be changed"; the drawing shows that moment (the pump still); "Teraz" (now)
  goes back. The case #515 fixes — a moment whose history has not loaded yet, with a stale flame or
  pump signal — is not brought about on the bench; the page's tests cover it.

**The README's pictures** (#511; X.5 and W30.5 of the plans): taken on instance 6 (stand-alone,
tank, radiators and the floor on drive A, control on), read only, in English and Polish:
`overview` 1280×1000 and `curve` 1192×539, the README's own sizes; the control row reads "Control"
and the curve card has the floor's own. Taken at 15:27–15:28 UTC, English and Polish back to back,
with the boiler heating under control and three rooms calling. A first pair at 14:09–14:10 was taken
28 s apart, the English one heating and the Polish one idle, so it was taken again. No console or
page error; the overview's text scan finds only "Control: internal error", that alarm's own name
(off). The other pictures in `docs/images/` (Burner, the chart, the dashboard's alarms and "Boiler now") hold no
"experimental". They went into `dev` with #519 and into `qas` with #520 (code an).

### 4.2 `qas` 46eb16c2: the runner's fixes after code am (code an, 2026-12-16)

Narrowed to the runner's changed scenarios (#520's "J4 impact"), plus V3, whose steps #519 moved
into `delay_start` (L60), and N12 for the new base check on the entity instance. The plugin and its
pages did not change, so no DB1 and no look at the pages; by hand only reads after the runs. All
seven passed, the four batches side by side, 20:09:53–20:26:06 UTC; the plugin's log clean on 1, 3,
7 and 8 after.

| ID | Instance | Time (UTC) | Result | What it showed |
|---|---|---|---|---|
| S3 | 8 (stand-alone) | 20:09–20:12 | pass | the floor's circuit taken off first; a curve saved 0.02 steeper under control: the override held at 90 of 90 polls through 90 s, no `setpoint 0` (39.9, then 40.3 from the new run), journal `settings`, `kept_at_save`, `stopped`, `started`, `took_over`; control still heating; the circuit put back after — S4's base check found it again (L57; L61) |
| S4 | 8 | 20:12–20:15 | pass | the base check passed, the floor's circuit back; the floor's drive regulating first (target 29.6, command 29.5 read back, no failed write); the save handed back: `setpoint 0` sent, journal `handed_back` and no `kept_at_save`, the plugin's log "The settings save hands the boiler back (mixing_holding)" at 20:13:43; control switched off by the runner at the end (20:14:44) and the circuit there, as at 15:26 UTC before the run |
| V3 | 1 (gateway) | 20:09–20:15 | pass | as on code am through `delay_start`: VT's delay shown as `activation_delay`, nothing held through it, VT's helper off, then heating 120 s after |
| V6 | 1 | 20:15–20:20 | pass | heating at 30 of 30 looks, no CH off to the boiler, journal `delay_hold`; the reason `activation_delay_held` now reported where it was: "at 24 of 30 looks, 20 to 135 s after VT's 'off'" (L59) |
| R18 | 3 (relay) | 20:09–20:15 | pass | VT's delay of 120 s on the relay, the plugin idle first: VT's helper off at 24 looks, up to 115 s after the delay was first shown, with no "on" to the relay; one "on" at 120 s (L58) |
| R19 | 3 | 20:15–20:26 | pass | heating at 30 of 30 looks, "Heat call" on, no "off" to the relay, journal `call_on`, `delay_hold`; the reason held "at 24 of 30 looks, 20 to 135 s after VT's 'off'" (L59) |
| N12 | 7 (entity) | 20:09–20:12 | pass | the new base check passed with the entity instance's floor; the curve's save on a held entity still hands back: `setpoint 0` sent, journal `settings`, `handed_back`, `stopped`, `started`, `took_over` |

## 5. The starts criterion

Not run: nothing in 67dc3dee changes when heating starts or stops in steady running (#513 changes
only what a settings save does); the last 24-h run passed
([`0.2.3.md`](0.2.3.md), section 5).

## 6. Not run, and why

- R18: stopped by the runner at once on code am (L58); run on code an (4.2).
- R6, the plugin's own delay on the relay path, gone since I12.8: only its not-run text changed on
  code an.
- EMS-ESP under control, and a VT thermostat renamed in place: no instance runs them (#517); the
  in-process tests cover them.
- #515's pending-history case: section 4.1.
- Everything not in 4.1 or 4.2: unchanged since it passed on codes aj to al.

## 7. Findings and known limits

No finding in the plugin, on code am or an.

| # | Item | Weight | Follow-up |
|---|---|---|---|
| L57 | S3 runs on the stand-alone instance, whose set-up always adds the circuit "Floor" behind a mixing valve on drive A (`setup_instance.py`, `MIXING_ROLES`); drive A holds whenever control holds the boiler (`mixing_drive.py`), and the plugin refuses the carry with `mixing_holding` by design, so S3 fails there every time. By hand without the circuit it passes | the runner | fixed in #519 (S3 without the floor's circuit, the refusal in a new S4); passed on code an (4.2) |
| L58 | R18 stops as not run at its start (`_NO_PLUGIN_DELAY`), yet #517's "J4 impact" names it for VT's 120-s delay holding a start on the relay path: that case has no scenario on VT 12.1 (V3 and V10 are the gateway's) | the runner | fixed in #519 (R18 on VT's delay through `delay_start`); passed on code an (4.2) |
| L59 | V6 and R19 pass "the reason `activation_delay_held` while VT waits" on any look holding it, but print only the first three looks (`devenv/j4/vt_boiler.py`, `judge_held`); here those read `['outdoor_sensor', 'demand']` (V6) and `['demand']` (R19), so the result does not show the looks it passed on | low, the runner | fixed in #519 (`held_where`); seen on code an (4.2) |
| L60 | #520's "J4 impact" asks for S3, S4, R18, V6 and R19, but not V3, whose steps #519 moved into `delay_start` (`devenv/j4/vt_boiler.py`); its list of pull requests says only that R18 shares V3's steps: a changed scenario left out of what to run | low, the change list | V3 run on code an and passed (4.2); for the coding session: name every scenario whose code a change touches |
| L61 | S3 puts the floor's circuit back through `setup_instance.ensure_mixing_circuit`, which stores it without `mixing.mixing_shift`; the set-up's entry had it stored as 0.0 (S3's base line against S4's). The page shows a missing shift as 0.0 (`websocket_api.py`) and S4 passed after it; the base check compares stored keys only, so it does not see the difference | low, the runner | for the coding session: the circuit put back as the set-up stored it, or the base check reading a missing key as its default |
