# Plan 0.2, step I31 — Before the release candidate

Status: planned 2026-12-11 with the owner's answers of the same day to the list of what is left
before 0.2.3's release candidate; I31.1 to I31.3 built the same day at the owner's word, on their
own branch with one pull request to `dev`. History once built: only the ✅ of a finished step is
added.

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

## J4 impact

I31.1, I31.2 and I31.5 are the page's and the alarms command's words only; I31.3 changes fields no
code reads but the loader. DB1 (`devenv/j4/vt_dashboard.py`) reads `vtherm_smart_boiler/alarms` as the
widget does and checks every check point's codes are strings, as the verdict's added codes are.
No scenario brings about fewer than 5 complete burns on the Burner tab nor a diagnosis worth a
look: the vitest and in-process tests cover both.
