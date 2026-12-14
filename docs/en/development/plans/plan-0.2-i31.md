# Plan 0.2, step I31 — Before the release candidate

Status: planned 2026-12-11 with the owner's answers of the same day to the list of what is left
before 0.2.3's release candidate; I31.1 to I31.3 built the same day at the owner's word, on their
own branch with one pull request to `dev`. History once built: only the ✅ of a finished step is
added.

**Release (the owner, 2026-12-12).** 0.2.3-rc.1, the first release candidate, is the plugin's code of `qas` 582a19b — beta.8's with F36 and L54 (#465), I31.1 to I31.5 (#466) and I31.6 to I31.8 (#468) — with the version, and #472 at the owner's word: the texts with a count, right for any number, and real screenshots in the README and the release's notes; its J4 the testing session's runs on `qas` bdc1a78 to 582a19b (no fault in control).

**Release (the owner, 2026-12-13).** 0.2.3, the first release, is the plugin's code of `qas`
1ff1d19 — the release candidate's (which already held F39's fix, #476) with I31.10 (#482, #483), the stop's
hand-back wait (#486) and I31.11 (#489) — with the version; its J4 the testing session's codes aj,
ak and al (no fault in control; F39 and F30 fixed and checked). The criteria on the owner's boiler:
4 and 7 suffice as they are, 6 is shown by the host's outage, the hand-backs at every stop and the
bench (the owner, 2026-12-13). Its notes describe the whole plugin, as the first release; the
releases after it take the owner's Changed / Fixed / Diagnostics format.

**Release (the owner, 2026-12-14).** 0.2.4 is 0.2.3's code under the GNU Affero General Public
License v3.0 (AGPL-3.0-only): free only for open-source projects, no commercial offer for now; the
license's text in the integration's folder too. Released 2026-12-14; then (the owner, same day)
its title "Smart Boiler v0.2.4", every release's from then on, and its notes the whole plugin's
description as 0.2.3's, the only release left after the owner removed the older ones. 0.2.3 and the pre-releases before it stay under the Apache License
2.0, which cannot be taken back from a copy anyone took; the owner removes them from the releases
page.

## Where this comes from

After 0.2.3-beta.8 was tagged, the owner sent two screenshots from the real boiler (2026-12-11):

- the VTherm Dashboard's **Boiler: alarms and warnings** said "No alarm or warning — a check
  point needs a look", without saying which;
- the Burner tab showed its typical burn and its short burns from very few complete burns, the
  long ones cut by a gap in the boiler's record.

The owner then asked what is left before the release candidate and answered the list point by
point.

The read-only session's result came the same day (I31.4, I31.5).

## The owner's decisions (2026-12-11)

1. F36 and L54 (#465) go to `dev`, then to `qas` with what follows.
2. The Burner tab's burns cut by a gap: the session with access to the owner's Home Assistant
   checks them first (read only). A fault of the plugin it finds is fixed before the release
   candidate, as the starts criterion rests on these burns (I31.4).
3. The tiles say when there are too few full burns (I31.1); the alarms' summary says exactly
   where the problem is (I31.2).
4. O5, the margin of 5 K over a floor alone, stays; it is looked at again with data.
5. The testing session's starts criterion and its report are waited for.
6. The quiet days of "The way to 0.2.3", step 2, are not waited for: the owner's installation did
   not change.
7. The read-only check of step 4's criteria runs in a session of the owner's own; its prompt was
   given the same day.
8. I22.16 is done: the owner's boiler already runs on the OTGW's MQTT route under control (I31.3).
9. No new full J4 before the release candidate: the full pack on `qas` bdc1a78 and the changes'
   scenarios since are enough.

## Steps

- **I31.1 ✅ Too few full burns.** With fewer than 5 complete heating burns in the time shown
  (`FULL_BURNS_NEEDED`, `frontend/src/burner.ts`), the Burner tab's **Typical burn** and **Short
  burns** show "—" and "too few full burns to judge", with the count, instead of a figure such as
  100 % from one burn. The counts are the line under the tiles' (`tileBasis`); before the plugin
  has answered nothing is said either way. The sensors keep their values: the page only.
- **I31.2 ✅ The alarms' summary names the check point.** With no alarm or warning on, the
  summary names each check point that needs a look with what it found, else each that cannot be
  checked now; alarms alone not judged keep the old words, their list right below. The diagnosis's
  check point (`vtherm_smart_boiler/alarms`) gives, after its verdict "worth a look", the codes of
  the problems the diagnosis found, shown by their reasons' words on the widget and by the MCP
  tool `alarms`.
- **I31.3 ✅ I22.16 at the owner's word.** The device template `otgw`: the route `otgw_mqtt`
  becomes `verified: real_device`, and `dhw.enable_kept_by` for `gateway_standalone` becomes
  `device` — a stand-alone gateway kept hot water allowed through its restart of 2026-12-08, PIC
  reset included. `device-connections.md` (EN, PL) says the same. The owner declared it done
  after three days under control instead of the week I22.16 asked for; the deliberate hand-back
  is checked by the read-only check of step 4's criteria (decision 7).
- **I31.4 ✅ The Burner tab's burns cut by a gap** — waited for the read-only session's result
  (decision 2; `research/2026-12-11-alarms-burner-tab-check.md`). No fault of the plugin: each of
  the four cut burns ends at the second the plugin stopped — a host's hang and three restarts of
  Home Assistant on 2026-12-11 —, and the flame's history is unknown only there. The long burns
  were real (the boiler's own start counter stood still through them), and each restart really
  stopped the burner: control hands the boiler back when Home Assistant stops, as designed, and
  the stand-alone gateway's boiler, released, stops heating until control takes it again. The
  change between two looks at 23:20 and 23:23 was the last 24 h moving past a burn's start, which
  the tiles then counted from one complete burn — I31.1's case. Marked done with that reason.
- **I31.5 ✅ F37: an alarm that is off is not "cannot be judged".** The same check found
  `alarm_low_flow` among the alarms that cannot be judged now on the owner's boiler, whose rooms
  report no valve opening: its entity is created (its feature is not off by the settings), then
  unavailable while the rooms tell it nothing. `vtherm_smart_boiler/alarms` now leaves out an
  alarm whose feature is inactive at run time too (`feature_active`), as its comment always
  meant; the in-process test of a zone reporting no valve asks the command.

## After J4 on `qas` bdc1a78 to a3c6d52 (2026-12-12)

The testing session's list of 2026-12-12, none of it holding the beta up. The owner, the same day:
"make the corrections, then the next tests on `qas`, and if all is well the release candidate
goes". Points 3 and 4 stay as they are, as proposed: O5's margin of 5 K, decided on 2026-12-11
(decision 4), looked at again with data in 0.3 — tying it to the boiler's hysteresis needs that
hysteresis, unknown for most boilers; and the Burner tab's histogram keeps its count of short
burns beside the tiles' "too few full burns", a count and not a judgement.

- **I31.6 ✅ F38: a mixing valve's words under the drawing cut in Polish.** Under the circuit the
  drawing holds three lines; "zawór mieszający · zadana 29,6 °C · sterowanie go nie prowadzi"
  needed four, cut with no full text seen (1280 px, the page and the dashboard). Under the drawing
  the valve's state is now said in the short words its tile and its lane use ("nie prowadzi",
  `mixing.short_<state>`); the block's tooltip holds the whole words with the mixed water
  (`Label.full`), as does the list under a narrow drawing. The preview takes `?mixstate=off`, and
  the screenshot `desktop-pl-plugin-mixing-off` shows the three lines whole.
- **I31.7 ✅ The empty state of the mixing setpoint's sensor in the history** (instance 6,
  2026-12-11 20:38): Home Assistant's recorder writes an empty state when an entity leaves the
  state machine without an entity registry entry kept (`recorder/db_schema.py`,
  `States.from_event`); an entry unloaded with its entities kept writes "unavailable"
  (`helpers/entity.py`, `async_remove`). The plugin removes the sensor from the registry only
  where the saved options no longer create it (`_remove_stale_entities`): the circuit not a
  mixing valve the plugin runs, or control not set up. No fault; no change. Which save it followed
  is for the bench's log of that minute to say.
- **I31.8 ✅ The pack.**
  - V9 (`devenv/j4/vt_boiler.py`, I26.1): the burner going out by itself while VT's "off" is held
    — the boiler's setpoint clipped to 20 °C behind the gateway (`clip_setpoint`, `at: boiler`),
    too hot, its heating still enabled — ends the hold at that step; neither V6 nor R19 ever saw
    it. Its tests on the stand-in instance pass on I26 and fail on the rule before it.
  - DB1 only looks (`LOOKS_ONLY`, `run.py`): no clean state before it, no reset after, and its
    reload of the plugin's entry only with control off — on 2026-12-10 its switch-off cost a
    starts measurement its window.
  - The set-up script run again stores the mixing circuit it adds with its slope and shift as the
    page saves them (`enter_mixing_curve`): a fresh set-up stored them with the main curve's save,
    one run again found that curve there and saved no page.
  - Not now (0.3): checking I26.2's learned hold against the returns it learns from, which needs
    days of data, and MV3's branch for VT cycles over 30 min, which needs a bench whose cycles are
    that long.
- **I31.9 ✅ F39: the Status tab's alarms.** The testing session's report of J4 through `qas`
  ef3e819 (#474): the Smart Boiler page's Status tab still listed "Low flow" as unknown where its
  feature is off — F37's case, which the alarms command fixed but the page reads the entities
  itself. The installation answer now names the feature of each of the plugin's entities
  (`features_of`); the page leaves out an alarm whose entity is unavailable while the Features
  sensor shows its feature `inactive`, and keeps one only unknown. Before the release candidate,
  at the owner's word ("option A", 2026-12-12).

## After the release candidate on the owner's boiler (2026-12-13)

The owner saw "Cannot be judged now: Heating hysteresis drifting, Water pressure falling" on the
VTherm Dashboard after weeks of running. A read-only session on the owner's Home Assistant counted
both rules on the plugin's own history copy and the owner's database: no data was missing and the
plugin counted right; the rules themselves could not be met (`research/2026-12-13-alarm-trends-check.md`).

- **I31.10 ✅ Two early warnings that could not be judged.** At the owner's word (2026-12-13), each
  change checked first on the owner's history, hour by hour over 291 hours.
  - *Water pressure falling.* With the boiler burning 87 % of the day only 7 still readings came
    in a day, 20 needed. And with the pump running, the flame off, the sensor read some 0.45 bar
    more: such moments made the fitted slope negative for days and would have compared the pump's
    moments with still ones. Where the pump's own signal, else the boiler's heating mode, is
    known, moments with the pump still and with it running — each so for the 10 min before — are
    now compared apart: the still ones first, the running ones where those are too few (a pump
    that runs all season, as the simulated boiler's, keeps being judged as before); the recent
    window grows from 24 h to 48 h, then 72 h, until it has 15 samples, never into the baseline,
    which keeps 20. Judged in 288 of 291 hours instead of 158, with no warning; a slope fitted
    within each day gained nothing, and 10 samples warned falsely for 45 hours.
  - *A change of exactly the limit.* 1.4 − 1.6 bar is −0.2000…02 as floating point and warned,
    1.5 − 1.7 is −0.1999…96 and did not: every trend's change is compared rounded to 6 decimals.
  - *Heating hysteresis drifting.* Under control 95 % of the burns end with VT's call; the burner
    stopped by itself while asked in 1 burn in 20, never 10 pauses a day. Where the burns end with
    the call — at least 10 ended with it, own stops in no more than 20 % — the drift is off with
    the reason "does not apply"; a call still on 60 s after the flame is an own stop, so the
    plugin's hold of VT's "off" counts as the call's end, whatever its length.
  - *What a trend lacks.* While a trend cannot be judged for too few samples, its entity, the
    alarms command (`shortfalls`), the VTherm Dashboard's alarms widget, the Smart Boiler page's
    Status tab and the AI tool say which window lacks how many, as "still readings in the last
    72 h: 7, needed: 15".
  - *Against the literature* (the owner's request, 2026-12-13;
    `research/2026-12-13-alarm-trends-literature.md`; the sources added to
    `docs/en/specification/literature.md`): the pump's push and its sign by the sensor's place
    (the point of no pressure change), the slope fitted per installation (EN 12828, Boyle's law),
    the 0.2 bar against normal loss and the 0.05 bar/K guard (Worcester Bosch), the windows'
    trade-off (change detection), "does not apply" (ISA-18.2's suppressed by design, NIST APAR,
    Guideline 36), the rounding (Goldberg 1991) — all supported; no source for the figures 15,
    20, 72 h, 20 %, 60 s, nor for the boiler's flow at rest standing for the system's water.
    One gap fixed at the owner's word: ISA-18.2 makes a suppressed alarm a state of its own, and
    the Status tab listed one among the clear ones without why. An alarm that is off with a
    reason that says it cannot apply — `burns_follow_call`, or `circuit_not_measured` where no
    circuit's own flow is measured — is now folded apart as **not applicable**, with its reason
    and without its limit. Low flow with a bypass needs nothing: its feature is inactive by the
    settings, so it has no entity.

## After J4 on `qas` de7e9ac and the release criteria check (2026-12-13)

The testing session's J4 on `qas` de7e9ac (code ak, #488) reproduced F30 with its cause and found
the pack's L55 and L56; the owner's read-only session checking the release criteria on the
owner's boiler found the AI tools telling the hold of VT's "off" as a temperature. The owner
(2026-12-13): fix what was found, update the tests widely; criteria 4 and 7 suffice as they are.

- **I31.11 ✅ F30, L55, L56 and the hold's unit.**
  - *F30* (`core/boiler_call.py`): with a command kept through the recognition period, control
    decides while Home Assistant starts; VT's helper came up "off" for 0.1 s until VT set it on,
    and "gives no heat" went on, `vt_not_calling`, for that moment. While a start's blockers alone
    stand (`starting`), it keeps its last value whatever control decides, but for a hand-back or
    the boiler's fault, told at once.
  - *L55* (`devenv/j4/restart.py`): B3's verdict from named checks (`named_verdict`); a FAIL
    names each check that failed in the notes.
  - *L56*: B3's second way to pass the hand-back, a "hand" line in `docker logs`, never found one
    — Home Assistant logs warnings and above, and a confirmed hand-back logs none. It now reads
    the journal's `handed_back` before `stopped`; `hand_back_unconfirmed` (#486) is no pass.
  - *The hold's unit* (`llm.py`): the journal tool told `vt_off_hold`'s seconds as a temperature,
    converted to °F where Home Assistant shows °F, and its rule through control's reasons. It
    now tells `value_s` and `previous_s` with "held 60 s" and "was 90 s", the rule in the page's
    words. Widely: every journal kind is told in both languages with its words and no
    placeholder left, a water value in Home Assistant's unit, and a kind whose text names a value
    must be a water or a seconds kind (`JOURNAL_WATER_KINDS`, `JOURNAL_SECONDS_KINDS`); the
    page knows every kind the journal keeps.

## J4 impact

I31.1, I31.2, I31.5 and I31.6 are the page's and the alarms command's words only; I31.3 changes
fields no code reads but the loader. I31.8: V9 brings about the burner going out during the hold
on the gateway instances, and DB1 runs as the instance is. DB1 (`devenv/j4/vt_dashboard.py`) reads `vtherm_smart_boiler/alarms` as the
widget does and checks every check point's codes are strings, as the verdict's added codes are.
No scenario brings about fewer than 5 complete burns on the Burner tab nor a diagnosis worth a
look: the vitest and in-process tests cover both. I31.10: DB1 reads `shortfalls` as the widget
does and checks their shape; an instance set up afresh lacks its trends' baseline, so DB1 meets
them. No scenario brings about 8 days of burns ending with the call, nor a recent window short
while the baseline is full, nor the pump's push on the pressure: the core tests cover them. The
Status tab's "not applicable" group is the page's alone: the vitest tests cover it. I31.11: B3
(`devenv/j4/restart.py`) restarts Home Assistant with control on, and checks "gives no heat"
steady across it — where VT's helper was off just before the restart, F30's case; its named
checks and its hand-back from the journal are the pack's own. The AI tools' words are not run on
the bench: the integration tests cover them.
