# Plan 0.2.5, item 4 — I23.5: a settings save without a hand-back where the write path lapses by itself

Status: planned 2026-12-16, revised the same day after the plan's critique; not started. Built only
at the owner's word, after the owner's approval of this plan (🔒), through the flow of `CLAUDE.md`,
"Building a step with subagents" — `sb-coder` on Opus, as the change is on the control path.
History once built: only the ✅ of a finished step is added.

**Approved by the owner on 2026-12-16:** D1 (a), D2 (a), D3 (a), D4 (a), D5 (a), as recommended.

## Where this comes from

- `plan-0.2-i23.md`, "For consideration — a settings save without a hand-back" (I23.5, the owner,
  2026-12-08): every settings save reloads the plugin, and a reload hands the boiler back (the
  review's question 10, kept as built at K4 — scope §11, answer 10; P-67, Z4-08). On a stand-alone
  gateway a hand-back stops heating: the owner's first day under control had three saves and three
  extra burner starts.
- `plan-0.2.5.md`, item 4: built in 0.2.5 (the owner's decision of 2026-12-15), with the facts
  checked on 2026-12-15 (`research/2026-12-15-0.2.5-literature-check.md` §2.3, git-ignored).
- Raw notes of this plan and of its revision: `research/2026-12-16-i23-5-plan-notes.md`
  (git-ignored).
- Why it matters: each burner start costs unburnt gas and wear (DESNZ 2026, *Boiler methane
  emissions report*; Bennett et al. 2019 — `docs/en/specification/literature.md`, "Burner
  cycling").

## The owner's decisions

- **2026-12-08 (I23.5's text):** no hand-back at a reload where the write path lapses by itself
  (an expiring setpoint: the OTGW, EMS-ESP) and the saved settings keep control allowed; if the
  plugin does not come back, the boiler returns to its own control within the lapse, as when Home
  Assistant stops. Where the device holds the last value (ESPHome, a held entity, a relay), the
  hand-back stays. Negative tests: a reload that fails, one that changes the write path or the
  connection, one that switches control off, one during a hand-back owed.
- **2026-12-15 (`plan-0.2.5.md`):** built in 0.2.5; "the same write path and connection"; a
  picked entity declared expiring counts with the OTGW and EMS-ESP; on a stand-alone OTGW the lapse
  is worded "heating stops", not "returns to its own control"; the OTGW's `CH=` and `MM=` never
  lapse; negative tests add a reload slower than the lapse (60 s), then control taken up cleanly;
  scope's "every exit" brought in line, EN and PL; a J4 scenario only where the runner can bring it
  about.

## Facts

### Verified (code on `dev` 57a9af3e; Home Assistant 2026.11.3 as installed in `.venv`)

How a save reloads, and where the hand-back runs:

1. The plugin's only reload of its own is its options listener `_async_options_updated`
   (`__init__.py:1555-1584`, registered at `__init__.py:187`), which awaits
   `hass.config_entries.async_reload` in its own task (`__init__.py:1584`). A save equal in
   `reloaded_options` (all but the level and the sidebar page, `const.py:83`, `const.py:198-201`)
   reloads nothing. Every options write reaches it: the settings window (`config_flow.py:5617`), the
   Boiler page's saves through the options flow (`websocket_api.py:952`, `settings_ws.py:254, 587`),
   the repairs that change settings (`repairs.py:117, 200, 246`), and the rename follower
   (`_follow_renames`, `__init__.py:1762-1789`): an entity the options name gets another ID, the
   units' kept names follow at once (`unit.rename_entity`), and the options are written
   (`__init__.py:1786`); where only a unit that hands back kept the name, the entry is reloaded with
   `async_schedule_reload` (`__init__.py:1788`), not through the listener.
2. Home Assistant's reload is the unload, then the setup, under the entry's `setup_lock`; an unload
   that returns `False`, or an entry disabled meanwhile, ends it with no setup
   (`config_entries.py:2659-2694`, `2688-2694`). The reload awaits `async_unload` → the entry's
   `async_unload` → the plugin's `async_unload_entry` directly, in the caller's task
   (`config_entries.py:2689`, `2647-2648`, `1171`). Update listeners run as tasks of their own
   (`config_entries.py:2876-2881`).
3. A disable sets `entry.disabled_by` first, then calls `async_reload` (`config_entries.py:2709,
   2724`); a removal holds `setup_lock` and unloads before it deletes the entry
   (`_async_remove`, `config_entries.py:2405-2415`): during the unload nothing on the entry says it
   is being removed. Whichever of a save's reload, a disable, a removal or a manual reload takes
   `setup_lock` first unloads first; the others wait.
4. Home Assistant's stop (`core.py:1210-1247`): Stage 1 runs the shutdown jobs while the state is
   still `running` (`core.py:1210-1228`); `set_state(CoreState.stopping)` comes after
   (`core.py:1247`). `hass.is_stopping` is true only in `stopping` and `final_write`
   (`core.py:515-517`), so it is false while a shutdown job runs. Stage 1 starts every job in one
   loop with no `await` (`core.py:1214-1218`): a job added after that loop is not run.
5. The unload stops the control units first — "hand back before anything else goes" — then the
   hot-water request, the journal, VT's manager, the platforms, and the coordinator in a `finally`
   (`__init__.py:1185-1209`). The unit's shutdown job `_async_shutdown` calls the same
   `async_stop` (`control.py:1739-1743`).
6. A unit's stop (`control.py:1745-1797`) cancels a running step, then makes the stop's hand-back
   within `STOP_BUDGET_S` 15 s, each write capped at `STOP_WRITE_TIMEOUT_S` 3 s
   (`control.py:367-369`; `_async_stop_hand_back`, `control.py:1830-1840` →
   `_async_hand_back_owed_now`, `control.py:5045-5062` → `_async_hand_back_writes`,
   `control.py:4092-4101` → `_async_try_hand_back(new=True)`, `control.py:4103-4155`), marking the
   debt in the store before any write. A stop that runs out of its budget leaves the debt owed
   (`control.py:1771-1778`). The last command is kept at a stop (`_forget_last_command` returns
   `False` while stopping, `control.py:2382-2390`). A debt still owed at the stop raises the
   persistent "hand-back owed" issue (`_stop_issues`, `control.py:1809-1828`).
7. The new run restores what the last run stored (`restore`, `control.py:1420-1537`): the boiler
   held counts as a hand-back owed (`_hand_back_pending = … or self._holding`). Decision 3 gives the
   last command again at once (`_plan_restore`, `control.py:1597-1628`) only where the stored
   control section equals the one running (`self._taken_with != self._raw` refuses,
   `control.py:1617`), with the wish on, no latch or error, the store readable, and no blocker but
   Home Assistant starting or VT's settings unknown; the restored setpoint within the limits as the
   options give them now (`_within_limits`, `control.py:1630-1645`, PB-11). While a restore is
   pending the owed hand-back waits (`async_hand_back_owed`, `control.py:1678-1681`); a pending
   restore may wait the whole recognition period for its write target or the boiler link
   (`_follow_restore`, `control.py:2833-2834`); the first write folds the debt (PB-13); a restore
   that gives way makes the owed hand-back (`control.py:2853-2854`). A carried debt shows no repair
   issue within the start grace of 60 s (`_report_owed`, `control.py:4976-5000`; `_in_start_grace`,
   `control.py:4952-4956`). The control unit is built and `restore` runs early in the setup
   (`__init__.py:150-152`); its first step only after the platforms are forwarded, when the stored
   wish comes back (`async_restore_enabled`, `__init__.py:179-182`, `control.py:1719-1737`), then
   every `CONTROL_TICK_SECONDS` = 10 s (`const.py:122`).
8. So today a save with the control section unchanged is a hand-back, then decision 3's restore; a
   save that changes it is a hand-back, then a new session. Either way the boiler gets the whole
   hand-back for a few seconds.
9. The recognition period starts again at the unit's start, a reload included
   (`core/zone_watch.py:8-15`). After a reload the coordinator's source rhythms are empty
   (`coordinator.py:681`), so a signal's age limit is none and the link is judged by availability
   only (`coordinator.py:2133-2139`): the new run's first step can write.
10. A failed setup stops the units it built, which hand back what is still owed
    (`_async_setup_failed`, `__init__.py:334-378`); options that cannot be read stop the setup
    before any unit is built and report a stored debt for good (`__init__.py:113-135`,
    `_async_report_owed_from_store`). O1 hands a wish over in memory, per entry, to the next run
    (`coordinator.py:4124-4127`, `1163-1172`).
11. The journal writes `handed_back` (or `hand_back_unconfirmed`) at any stop where its last look
    saw control holding the boiler (`journal.py:314-350`).

What the write paths write, and what proves a write:

12. Gateways (opentherm_gw, `writers.py:802-846`; firmware MQTT, `writers.py:899-927`):
    `CS=<lowest>`, `CH=1`, `CS=0` on every gateway hand-back (`writers.py:29-31, 828-846,
    917-925`). A gateway service's normal return proves nothing — pyotgw returns after a timeout of
    its own — and an MQTT publish counts once written to the socket, the firmware offline or not
    (`writers.py:33-35`, `902-905`).
13. A writable entity (`writers.py:511-573`): the lowest water temperature first wherever the
    release target is written — also with the timeout method (`writers.py:527-537, 562-567`). So
    EMS-ESP's hand-back writes `selflowtemp` at the lowest, which stops the burner until the
    device's own 60 s lapse; I23.5 removes that write where it carries.
14. A later attempt at the same debt (`new=False`) leaves a timeout setpoint out, and on a gateway
    whose commands went through once, `CS=<lowest>` (`_skip`, `control.py:4157-4176`); its baseline
    is set only with `new=True` (`control.py:4114-4115`). Every later hand-back path calls
    `_async_try_hand_back` without `new`: the setup's owed hand-back (`control.py:1683`), the restore
    that gives way (`control.py:2854`), the stop's owed branch (`control.py:5058-5061`). On EMS-ESP
    such an attempt writes nothing.
15. The guards repeat an expiring setpoint at the first control step at least `keepalive_s` (30 s by
    default, `KEEPALIVE_S`, `control_config.py:128`) after the last write (`core/guards.py:1085-1096`),
    so between two writes up to `keepalive_s` + one step passes; a keep-alive is "not a change, never
    judged" (`core/guards.py:150`); `written_at` is the last write attempt, failed ones included
    (`core/guards.py:282`). An MQTT entity writes its state only when its value changes (CLAUDE.md,
    Home Assistant facts), and EMS-ESP publishes every 10 s by default: no read-back shows which of
    several equal keep-alives arrived.

What each route declares (device files):

16. `otgw.yaml:15-32`: `CS` expiring, `expires_after_s: 60`, repeated every 30 s, never below 8 °C;
    `CH=` held (the PIC keeps it until `CH=1` or a reset), sent again with every keep-alive;
    hand-back `gateway_release`; `on_ha_stop: setpoint_lapses within 60 s`.
17. `ems_esp.yaml:15-20`: `selflowtemp` expiring, `expires_after_s: 60`, repeated every 30 s; the
    heating switch's write type unknown, "off" by setpoint 0, falling back within 60 s; hand-back by
    timeout, `timeout_s: 60`; `on_ha_stop: setpoint_lapses`.
18. `esphome_opentherm.yaml:16-20`: setpoint and heating switch held; hand-back by value;
    `on_ha_stop: held_until_restart`. `other_entity.yaml:17-20`: nothing known — the user declares.
19. `expires_after_s` is read only by the loader's schema and the files' checks
    (`device_template_loader.py:132, 141`; `core/device_template.py:306, 341`); control does not
    read it today. `on_ha_stop` is only checked against the write types
    (`core/device_template.py:77, 321-325`).
20. The device's timeout of the timeout method is 1–60 min. Stored as `hand_back_timeout_min`; the
    form suggests the device file's `timeout_s` in whole minutes (`config_flow.py:2688-2696`). Read
    for control by `_hand_back_timeout_s` (`control_config.py:1553-1567`), which takes nothing
    stored, an empty field or one out of range as 1 min — "rather too early than too late" for
    judging a release; the wrong way round for a carry, which needs the device's real lapse.
21. A heating switch picked is written wherever its write type is expiring **or held**
    (`control_config.py:2105-2107`, `WRITABLE_TYPES` at `control_config.py:1158`).

What a save may change while control holds the boiler:

22. The options flow refuses a save that changes what a hand-back goes through or what judges it
    while control holds the boiler — "control_holds_boiler" (`config_flow.py:5413-5428,
    5583-5600`; `fixed_keys`, `control_config.py:2631-2638`, with `HAND_BACK_KEYS`,
    `control_config.py:1216-1220`, and `RELEASE_JUDGED_BY`, `control_config.py:1228-1236`): the
    write path, the entities written, the gateway, the MQTT topics, the read-backs, the write
    types, the device's timeout. The lowest water temperature is fixed only while a hand-back is
    owed: one made after a change writes the new lowest first (PB-09, `control_config.py:1220-1225`).
    The topology and the answer on the thermostat terminals are not fixed. A repair, the rename
    follower or a hand-edited store can change options without the flow.
23. The hand-back route (`hand_back_route`, `control_config.py:972-988`): the write path, the
    gateway or the topics or the entities written, the read-backs.

Literature and interface documents:

24. OTGW firmware page (re-read 2026-12-16, https://otgw.tclcode.com/firmware.html): "A CS command
    with a value of 8 or higher must be repeated at least every minute as long as adjustment is
    needed. This is a vigilance check to prevent runaway heating in case the controlling program
    loses its connection, or crashes." "When external control of the control setpoint is disabled
    (CS=0), the CH enable bit is controlled by the thermostat." The page does not say what the
    gateway does at the lapse; the PIC 6.6 source (on record, `research/2026-09-24-otgw-topologies-f3-f7.md`)
    does: with an OpenTherm thermostat its setpoint and CH bit pass again; stand-alone, ID 1 = 0
    and CH enable 0 — heating stops. `CH=0` is kept through `CS=0` and the lapse until `CH=1` or a
    reset, masking CH enable under any later `CS` (CLAUDE.md, OTGW facts).
25. EMS-ESP (`research/2026-12-15-0.2.5-literature-check.md` §2.3): `selflowtemp` must be sent at
    least every minute or the boiler falls back to its panel's flow temperature — a user's test in
    EMS-ESP32 issue 376 saw the burner start within a minute of stopping a loop of `0`.

The user guide disagrees with the code (checked by the main session): §5.2 says a stand-alone
gateway "keeps 'heating off'" after a hand-back and that "the plugin sends no 'heating on' at such a
hand-back, on purpose" (`docs/en/user-guide/user-guide.md:1830-1838`); the code sends `CH=1` in
every gateway hand-back (fact 12), as scope §5 says (`scope.md:283`). Step I23.5.7 corrects the
paragraph.

### Assumed, not verified

- **A1.** A reload of the plugin on a real installation takes well under the carry's window, from
  the unload to the new run's first write. The window is the route's lapse less one control step,
  counted from the last write before the save (D3): 10 to 50 s after the save on a 60 s route,
  depending on when the last keep-alive went out. The only figure seen: hand-backs read back
  2.9–3.8 s after a settings save (`research/2026-12-13-hand-back-owed.md`). Not measured end to
  end; J4 logs it (S3, B7); the tests pin what happens when it is slower — today's rules after a
  restart, which are safe.
- **A2.** The OTGW firmware's MQTT commands reach the PIC within the firmware's resend window (5 s,
  up to 5 times, CLAUDE.md) — as for every keep-alive today.
- **A3.** A boiler on EMS-ESP whose `selflowtemp` is refreshed without a gap does not restart its
  burner (no other EMS-ESP behaviour forces one). Nothing in EMS-ESP's documents says otherwise.
- **A4.** The last setpoint write that went through (the service or the publish returned without
  error) and that the read-back shows reached the device — the base of D3's dating. No read-back
  can prove it for an equal value (fact 15); the final keep-alive (D3) covers that write being
  lost; both lost, the device lapses during the reload and the new run takes the boiler as after a
  short lapse (the cost: one extra start on a stand-alone gateway, as today's hand-back).

## What each route holds at the save, and what follows if the plugin never comes back

Only while heating (decision D4 below); with the final keep-alive (D3).

| Route | Held by the boiler's device at the save | The plugin never back: within about 60 s of the last write |
|---|---|---|
| OTGW (opentherm_gw or firmware MQTT), OpenTherm thermostat | `CS` = the plugin's water (lapses); `CH=1` (held — the state a hand-back also leaves) | the thermostat's own setpoint and CH bit pass again: the thermostat heats |
| OTGW, stand-alone ("nothing" on the terminals) | as above | ID 1 = 0, CH enable 0: **heating stops** — as after a hand-back, up to a minute later; the boiler's own frost protection only |
| EMS-ESP | `selflowtemp` = the plugin's water (lapses); no heating switch written by default ("off" is `selflowtemp` 0, `ems_esp.yaml:18`). A heating switch picked is written where declared expiring or held (fact 21): expiring, it lapses too; **held, the carry is refused** (R1.6) | the boiler heats at its panel's own flow temperature, which the guide asks to be set at least as high as the plugin's highest water — without room control, as after Home Assistant stops and as today's hand-back once its own lapse has passed |
| A picked entity: setpoint expiring, timeout hand-back, device's timeout 1 min stored | the plugin's water (lapses); a heating switch only if declared expiring | the device's own control, within its declared minute |
| ESPHome, a held or unknown entity, a held heating switch, a value or switch hand-back, a relay, a held mixing valve | — | not carried: the hand-back stays |

Neither `MM=` nor `maxmodulation` is written by control any more (the cap was removed;
`control_config.py:240`); a legacy cap still in force is not carried (rule R1.5; W18, item 5,
removes that code later, and the condition with it). `CH=0` or `chenable 0` is never left behind
by a carry: a save while control holds "off" hands back as today (D4).

## The rule built

**The route's lapse and the carry's window.** The lapse `L` of a route is the setpoint's own:
the connection's checked device file's `setpoint.expires_after_s` (OTGW 60 s, EMS-ESP 60 s; the
loader passes it on, fact 19); for a picked entity without a file's value, the device's timeout as
stored (R1.6: exactly 1 min); for an OTGW path with no checked file (an entry stored before the
connection field, `PATH_WRITING`), 60 s from the firmware page (fact 24). Unknown, or above 60 s:
no carry. The window is `W = L − CONTROL_TICK_SECONDS`; `W ≤ 0`: no carry. The carry is dated
from the last setpoint write before the save that went through (D3), not from the final
keep-alive.

**R1 — When a save carries control.** At a reload asked by the options listener (fact 1), the
unloading control unit makes no hand-back only where every one of these holds at its stop; any one
missing, the stop hands back exactly as today:

1. It controls: its session holds the boiler, control is on, the wish kept for the next run is not
   "off", it is not a unit that only hands back, and no hand-back is owed through an earlier route.
2. Its last command heats (D4).
3. No hand-back owed, no latch, no internal error, no restore still pending, no boiler-fault stop.
   The last setpoint write went through (no failed attempt after it), its age at the stop is finite,
   not negative and below `W`, and the route's read-back is reported and shows that value within
   `RELEASE_TOLERANCE_K` (the device has not lapsed, A4).
4. The control store writes (`control_store_failing` false, PB-16).
5. No legacy modulation cap in force (until W18, item 5, removes it; this condition goes with it);
   no mixing drive holding its entity.
6. The route lapses by itself — a pure rule `lapses_by_itself(control, lapse)` in
   `control_config.py`:
   - the OTGW, through `opentherm_gw` or its firmware's MQTT: the setpoint written as expiring, its
     lapse `L` known and at most 60 s, the gateway's release as hand-back, and a topology control
     allows (stand-alone with "nothing", or an OpenTherm thermostat);
   - a writable entity (EMS-ESP's and a picked one, D5): the setpoint declared expiring, the
     timeout hand-back, and the heating switch not picked, or picked and declared expiring (a held
     or unknown one that is written refuses, fact 21); the device's timeout read **raw**, never
     through `_hand_back_timeout_s` (fact 20): `hand_back_timeout_min` a number (not a flag) equal
     to 1; nothing stored or an empty field counts only where the connection's checked device file
     declares `hand_back.timeout_s: 60` (EMS-ESP, `ems_esp.yaml:19`), and refuses for a picked
     entity; any other value — out of 1–60, 0.5, 5, text, NaN, a flag — refuses;
   - never: a held or unknown setpoint write type, a value or switch hand-back, the relay.
7. The saved options keep control allowed with the same route: they read as control options, with
   control configured; no blocker for them (`_blockers_with(new control, new config, now)`, as O1
   judges a save, `control.py:1884-1911`); and `carry_route(old) == carry_route(new)`, where
   `carry_route` (new, `control_config.py`) is `hand_back_route` with the connection, the topology,
   the answer on the thermostat terminals, both write types, whether the heating switch is written,
   the hand-back method, the device's timeout as stored and the lapse `L`. An entity renamed in a
   route (fact 1) changes `carry_route`, so the rename's options write hands back through the new
   ID; a renamed entity outside the route (a zone's thermometer) keeps the carry.
8. The stop is that reload's, and only that reload's:
   - `async_stop(carry: bool = False)`: the carry is off by default. Only `async_unload_entry`
     passes `carry=True`, and only where all hold: the listener's request for this entry exists;
     the unload runs in the listener's own task (`asyncio.current_task()` is the task that made the
     request — a disable, a removal or a manual reload runs in a task of its own, fact 2–3);
     `entry.disabled_by` is `None`; `hass.state` is `CoreState.running`; and no shutdown job of the
     entry's units has begun.
   - `_async_shutdown` never passes it; it marks its unit "Home Assistant stops" before it waits
     for the lock, so an unload's stop that comes later refuses (fact 4: `is_stopping` is false in
     Stage 1).
   - The listener makes the request only where `entry.setup_lock` exists and is not locked right
     before it awaits `async_reload` (none without the attribute, none without a current task); it
     clears it in a `finally`. The task check is what makes it exact: a lock released with a waiter
     already woken still reads free.
   - No control step was running when the stop began (it is cancelled, and its state is not
     trusted).

The listener judges 6 and 7 against the saved options before the reload; the stop judges 1–5 and
8 again under the unit's lock, so a step between the two (an alarm, a latch, a hand-back) wins.

**R2 — What the unloading unit does instead of the hand-back.**

1. The final keep-alive (D3): the last setpoint written, within the saved options' limits
   (`within_write_bounds`, as `_within_limits`), and on a gateway `CH=1`; each write capped at
   `STOP_WRITE_TIMEOUT_S`.
2. The control state stored at once and awaited: the boiler held, the last command kept, nothing
   owed.
3. A write in 1 or a store in 2 that fails or times out → the hand-back as today, within what is
   left of the same `STOP_BUDGET_S` deadline (no new budget, no new `deadline`); a hand-back cut by
   the deadline stays owed, as today (fact 6), with its issue.
4. The carry handed to the next run **in memory only** (`hass.data`, per entry id, as O1's wish):
   the carry's time `t0` on the monotonic clock — the last write before the stop that went through
   (R1.3), converted once at the stop as `hass.loop.time() − (wall now − that write's wall time)` —,
   the window `W`, and `carry_route` of the saved options. Never written to disk: a restart or a
   crash never sees it.
5. No "hand-back owed" issue; the journal's new kind (working name `kept_at_save`) in place of
   `handed_back`; an INFO log line ("control carried through the settings save; the boiler's
   setpoint lapses by itself within a minute if the plugin does not come back").
6. Everything else of the stop as today: every timer, listener and tracker let go, the writer
   dropped, the shutdown job removed, the other repair issues as `_stop_issues` leaves them,
   nothing written afterwards.

**R3 — What the new run does.**

1. The carry is taken (removed from memory) first thing in `async_setup_entry`, whatever follows.
2. The control unit takes the session up where: the carry is fresh (`hass.loop.time() − t0 < W`,
   D2); its route equals `carry_route` of the options now; those options lapse by themselves; and
   the stored state holds the boiler with a heating last command. Then decision 3's restore runs
   with its condition "the control section equals the one the boiler was taken with" lifted for
   this case only; every other condition of decision 3 stays (fact 7). The restored setpoint within
   the limits now.
3. Freshness again at the restore's first write: while a restore pending under a carry waits (fact
   7: up to the recognition period), each step checks the age before anything is written. Past `W`
   the carry's exception is dropped and today's rules after a restart apply — with the control
   section unchanged, decision 3's restore goes on; changed, the restore gives way: the owed
   hand-back (R3.5), then a new session.
4. The debt is folded at the restore's first write (PB-13); no repair issue within the start grace;
   the journal's `took_over` as today; an INFO log line.
5. **The skipped hand-back, whole.** Where the restore does not happen or gives way — a blocker,
   control switched off meanwhile (O1), the write never possible, R3.3 —, the hand-back the old run
   skipped is made through the same route, with the options now (PB-09: the new lowest first), and
   whole: `CS=<lowest>`, `CH=1`, `CS=0` on a gateway; the lowest, then the device's timeout, on a
   timeout entity. Built as a flag, `_carried_whole`, set at the setup where a carry for this entry
   was taken at R3.1 with an age below `W` — whether or not R3.2 holds —, on the unit that makes the
   owed hand-back (the `_earlier` unit where the route the boiler was taken with differs, fact 7's
   `_carry_debt`). While it holds, `_async_try_hand_back` runs as `new=True` — its `_skip` and its
   baseline (fact 14) — on every path: the setup's owed hand-back when a blocker refused the restore
   (`control.py:1683`), the restore that gives way (`control.py:2854`), the stop's owed branch
   (`control.py:5058-5061`), and O1's "off" after the carry. It is cleared at the restore's first
   write, at the first attempt that went out whole (`_attempt_whole`), or at the hand-back's
   confirmation; an attempt that failed keeps it (the next writes every part again — a timeout timer
   armed once more only delays the release). Past `W` at an attempt the device has lapsed by itself:
   the flag is cleared and the attempt runs as after a restart (fact 14) — on a timeout route the
   lowest is not written then, as it would take the boiler again for a minute.
6. A carry absent, stale or not matching: today's rules after a restart (decision 3 only with the
   control section unchanged; otherwise the owed hand-back at the setup, then control afresh), with
   R3.5's flag where the carry was taken fresh.

**R4 — When the new run never comes.**

1. `async_unload_entry` ends other than `True` after a carry — `async_unload_platforms` returns
   `False` or raises, or anything after the units' stop raises (no setup follows, fact 2): treated
   as R4.3. The carry is dropped from memory, nothing more is written (the writer is gone), the
   device lapses within the window (the table above), and the persistent "hand-back owed" issue is
   raised from the store, as `_async_report_owed_from_store` does; the next start follows today's
   rules. Chosen over a hand-back-only unit made at that point: no second writer, no second
   budget, and the same outcome as R4.3, which the owner's text accepts ("the boiler returns to its
   own control within the lapse").
2. The setup fails after the control unit is built: `_async_setup_failed` stops the unit, which
   makes the hand-back whole (R3.5); its issues as today.
3. The setup fails before the unit is built (the stores or the options cannot be read): nothing is
   written; the device lapses within the window; the store says the boiler is held, so the
   persistent "hand-back owed" issue and SB-10's "not heated" issue (where a hand-back stops
   heating) are raised as today. The carry was taken at R3.1: a later setup never uses it.
4. Home Assistant stops between the carry and the new run's start: nothing more is written; the
   device lapses; the next start follows today's rules.
5. Home Assistant stops after the new run started: its shutdown job hands back, whole (R3.5) where
   the restore had not yet written.

## Decisions for the owner 🔒

- **D1 — Which reloads carry.** (a) Only the reload of an options write through the listener — the
  settings window, the Boiler page, a repair that changes settings, the rename follower's write
  (fact 1; where a renamed entity is in the route, `carry_route` differs and it hands back, R1.7).
  A reload from Home Assistant's integrations page, a disable, a removal and the rename follower's
  `async_schedule_reload` keep the hand-back: users reload to reset a fault, and J4's B1 and B5 and
  today's tests pin it. (b) Every reload while Home Assistant runs. **Recommended: (a).**
- **D2 — A reload slower than the window.** (a) The carry counts only within `W` (the route's lapse
  less one control step, from the last write that went through: 10–50 s after the save on a 60 s
  route); later, the boiler may have gone to its own fallback and today's rules after a restart
  apply (the last command again only with the control section unchanged, else the owed hand-back
  first, then control). (b) The carry counts for the whole recognition period (10 min) in the same
  run: the new run takes control up whatever the device did meanwhile. **Recommended: (a)** — only
  what the boiler still holds is carried; the rest is the tested after-restart path.
- **D3 — The final keep-alive, and what the carry is dated from.** No read-back can show which of
  several equal keep-alives arrived (fact 15), and a write's normal return proves nothing (fact
  12), so the carry is never dated from a write it cannot confirm.
  (a) The final keep-alive written (the setpoint, and `CH=1` on a gateway, once more as the old
  run lets go), the carry dated from the write before it. The device holds through the window if
  either of the two writes arrived. If the plugin never comes back, the boiler holds the plugin's
  value at most 60 s after the save.
  (b) No final keep-alive, the carry dated from the last write. The same window; the device holds
  through it only if that one write arrived; if the plugin never comes back, the boiler lets go
  20–60 s after the save, sooner than with (a).
  (c) The final keep-alive, the carry dated from it and the window shortened by one repeat
  interval. Rejected: a keep-alive goes out up to `keepalive_s` + one step after the last
  (fact 15), so the window would be 60 − 40 − 10 = 10 s at worst every time, where (a) uses the
  real age of the last write.
  **Recommended: (a)** — two chances for the device to hold, and the window resting only on a write
  that went through and that the read-back shows (R1.3).
- **D4 — Only while heating.** (a) Carry only while the last command heats; a save while control
  holds "off" hands back as today — on a stand-alone gateway that costs no start (it does not heat),
  and no `CH=0` or `chenable 0` is ever left behind. (b) Also while "off": `CH=0` stays in the
  gateway if the plugin never comes back; it blocks heating from any later controller's `CS` until
  `CH=1` or a gateway reset (fact 24) — with an OpenTherm thermostat that thermostat's own CH bit
  passes again once `CS` lapses, stand-alone the boiler heats not at all anyway, but the next
  controller gets no heat until it sends `CH=1` —; and EMS-ESP's `selflowtemp` 0 lapses to the
  panel's temperature. **Recommended: (a).**
- **D5 — A picked entity.** (a) Only with the timeout hand-back, the setpoint declared expiring, the
  device's timeout stored as 1 min, and any heating switch it writes declared expiring. (b) Also a
  value or switch hand-back where every target is declared expiring. (c) None: the OTGW and EMS-ESP
  only. **Recommended: (a)** — the owner's 2026-12-15 text names "a picked entity declared
  expiring"; a longer timeout would leave the plugin's water on the device for up to an hour.

Not offered as an option, for caution: a held mixing valve, a held heating switch, a legacy cap, a
hand-back owed, a latch or an error always hand back (R1).

## Steps

Each step is one agent's. `core/`-style rules first, with their tests; the control path in Opus.

- **I23.5.1 — The pure rules** ✅ (`sb-coder`; `sb-test-writer` beside it). The loader passes on the
  setpoint's `expires_after_s` from a checked device file (`device_template_loader.py`, the
  connection's writing in `control_config.py`). In `control_config.py` (no Home Assistant imports):
  `route_lapse_s(control) -> float | None` (the lapse `L`), `lapses_by_itself(control, lapse) ->
  bool` (R1.6, the device's timeout read raw) and `carry_route(control) -> tuple` (R1.7). In
  `core/` (a new module, e.g. `core/reload_carry.py`): the window `carry_window_s(lapse_s, step_s)
  -> float | None` (none where ≤ 0 or not finite); the verdict at the stop from plain facts —
  `carry_refusal(facts) -> str | None`, each refusal a named reason (R1.1–R1.8); the acceptance in
  the new run — `carry_taken(t0, now, window_s, route_then, route_now, lapses_now, held, heats) ->
  bool`; and `carry_fresh(t0, now, window_s) -> bool` for R3.3 and R3.5. Constants with their
  reason: `CARRY_LAPSE_MAX_S = 60.0` (facts 24, 25, the device files), the step
  `CONTROL_TICK_SECONDS`. Provisional, K4.
- **I23.5.2 — The unloading side** ✅ (`sb-coder`, Opus). `ControlUnit`: the listener's check against
  the saved options (R1.6–R1.7) returning the refusal or none; `async_stop(carry=False)` with its
  carry branch (R1 again under the lock, R2.1–R2.6, the fallback within the same deadline);
  `_async_shutdown` marking the unit before it waits; the time of the last write that went through
  (a new field: the guards' `written_at` counts failed attempts, fact 15); the property the journal
  reads. `__init__.py`: `_async_options_updated` makes the request (R1.8: the lock free, its task
  recorded; none running, or any exception: no carry) and clears it in a `finally`;
  `async_unload_entry` passes the carry only as R1.8 says, and its fallback R4.1 for `False` and for
  a raise. `journal.py`: `_handed_back_at_stop` writes the new kind where the unit carried.
- **I23.5.3 — The new side** ✅ (`sb-coder`, Opus). `async_setup_entry` takes the carry first (R3.1)
  and gives it to the control unit and to an `_earlier` unit; `restore` / `_plan_restore` accept it
  (R3.2); the freshness check before a pending restore's first write (R3.3); `_carried_whole` and
  its effect in `_async_try_hand_back` on every path (R3.5, R4.2, R4.5); log lines.
- **I23.5.4 — What it shows** ✅ (`sb-coder`). `core/journal.py`: the new kind; the page's journal
  (`frontend/src/journal.ts`, `frontend/src/journal-view.ts`) and its English key in
  `custom_components/vtherm_smart_boiler/frontend/translations/en.json`; the AI assistants' journal
  tool if it lists kinds. The page's bundle is rebuilt by the main session where
  `frontend/node_modules` is real (a linked one breaks CI's bundle check).
- **I23.5.5 — The options text** ✅ (`sb-coder` for `translations/en.json`; the Polish wording by
  `sb-docs-writer`). The menu's sentence "Saving reloads the integration: while control holds the
  boiler, it is handed back and taken again (a relay goes to its rest state and back)." says the
  new rule in plain words (where control carries on through the save, and that elsewhere it is
  handed back and taken again).
- **I23.5.6 — The tests** ✅, from this plan, not from the code; four parts, each one `sb-test-writer`
  agent:
  - **(a) The core rules** — "`tests/core`" below.
  - **(b) The unloading side and the races** — the integration tests under "Positive" and
    "Negative: the stop", "Negative: races" below.
  - **(c) The new run, failures and the lapse** — "Negative: the new run" and "Negative: the lapse"
    below.
  - **(d) The existing tests.** Every test that saves options while control holds the boiler on a
    lapsing route pins today's rule and is changed only as the rule says. 21 integration files call
    `async_update_entry` (`grep -l async_update_entry tests/integration/*.py`): `test_acceptance.py`,
    `test_building.py`, `test_config_flow.py` (with `test_every_options_section_says_saving_hands_back`
    and its `RELOAD_SENTENCE`, `test_config_flow.py:4391-4416`), `test_control.py`,
    `test_control_mixing.py`, `test_control_negative.py`, `test_control_settings.py`,
    `test_fahrenheit.py`, `test_freshness.py`, `test_history_copy.py`, `test_j4_mixing.py`,
    `test_j4_walk.py`, `test_journal.py`, `test_lasting_advice.py`, `test_options_meanwhile.py`,
    `test_panel.py`, `test_rooms_cannot_call.py`, `test_settings_ws.py`, `test_setup.py`,
    `test_vendor.py`, `test_websocket.py`. Each is gone through; each change is listed in the
    agent's report with the rule that makes it. The tests that reload through `async_reload` (a
    manual reload, D1) stay.
- **I23.5.7 — The docs** ✅ (`sb-docs-writer`): the list under "Docs to change", the user guide §5.2
  correction included.
- **I23.5.8 — J4** ✅ (**the main session**: `devenv/j4/` is outside every `sb-*` role's paths): the
  scenarios under "J4", registered where the runner lists them; the runner's own tests
  (`tests/test_j4_*.py`) by `sb-test-writer`.

## Tests

Every test asserts at control's level: what the boiler's device was sent (the simulator's command
log, the fake entities' writes), whether its override lapsed or the burner stopped, the repair
issues, the journal, the log, and that nothing raises. "The whole hand-back" means `CS=<lowest>`,
`CH=1`, `CS=0` on a gateway, the lowest then nothing more on a timeout entity, the relay's rest
state, the value or switch on a held entity.

### `tests/core` — the pure rules (I23.5.6 a)

- `route_lapse_s` and `carry_window_s`: OTGW and EMS-ESP 60 → window 50; a route with a 30 s lapse →
  window 20; a lapse of 10 or less → none; above 60 → none; missing, NaN, infinite, negative → none;
  an OTGW path with no checked file → 60; a picked entity → the stored timeout (60) only.
- `lapses_by_itself`: true for the OTGW through each path, stand-alone with "nothing" and with an
  OpenTherm thermostat; for EMS-ESP's options with `hand_back_timeout_min` 1 and with nothing stored
  (the file's 60 s); for a picked entity as D5 says. False for: a held or unknown setpoint write
  type; a heating switch picked and held, or unknown, that is written; a value or switch
  hand-back; the relay; an on/off contact or "I don't know" on the terminals; a topology missing;
  a lapse above 60 s or unknown; options not configured. The device's timeout, each alone:
  nothing stored on a picked entity, an empty field on a picked entity, 0, 0.5, 2, 5, 60, 61, -1,
  "abc", "1" as text (hand-edited: parsed as 1 — pinned either way as written), `True`, NaN,
  infinite → false except where written above.
- `carry_route`: equal for options that differ only outside it (the curve, the limits, a
  circuit's name, the decision interval, a zone's thermometer); different for each part alone —
  write path, gateway id, MQTT top or node, setpoint entity, heating switch, external switch, each
  read-back, connection, topology, thermostat answer, each write type, heating switch written or
  not, hand-back method, device's timeout, lapse. Mixed-up: old and new swapped gives the same
  answer; options with the gateway id and an MQTT topic both set compare by the path in use; a
  route entity renamed (old ID → new ID) differs.
- `carry_refusal`: none when every fact holds; each refusal alone, by name (R1.1–R1.8): not
  controlling, control off, the next wish "off", a hand-back-only unit, an earlier route owing,
  last command "off" or unknown, owed, latched, failed, restore pending, fault stop, last write
  failed, last write's age negative / not finite / at or above the window, read-back unavailable
  or showing another value, store failing, cap in force, mixing holding, not lapsing, saved options
  unreadable, saved options with a blocker, route changed, no request, another task, entry
  disabled, Home Assistant not running, a shutdown job begun, a step cancelled. Several at once:
  the first by the documented order, and never none.
- `carry_taken` and `carry_fresh`: taken at age 0 and just under the window; not at the window and
  after (the boundary pinned on both sides); for a 30 s lapse, not at 20 s; not for a negative age,
  NaN or infinite times or window, a window of 0; not where the routes differ, the options no
  longer lapse, the store does not hold the boiler, or the last command does not heat or is
  missing.

### Integration — with the simulator (`tests/integration/`, the `rig`)

Positive (I23.5.6 b):

- **On each lapsing route** — `opentherm_gw` stand-alone, `opentherm_gw` with an OpenTherm
  thermostat, the firmware's MQTT, EMS-ESP's options, a picked entity as D5 — control heating, a
  settings save that changes only the curve's slope: no `CS=0`, no `CS=<lowest>`, no `selflowtemp` at
  the lowest; the final keep-alive written once (D3); the simulator's override never lapses and the
  boiler never stops heating across the reload; the new run writes within its first step; the
  journal reads `settings`, the new kind, `stopped` (settings), `started` (settings), `took_over`,
  and no `handed_back`; no "hand-back owed" issue at any moment; afterwards one control loop, one
  shutdown job and the same state trackers as before (as TB-33's test).
- **The saved limits hold at once** (PB-11): the circuit's maximum lowered below the water written
  — the final keep-alive and the restore both within the new maximum.
- **The guards' memory carries over:** the one rewrite of the day, the values from before the plugin
  and the last fall-back survive the carried reload; a later real hand-back on EMS-ESP is judged
  against the read-back from before the first session, not the plugin's own value.
- **Two saves in a row** while control heats: at most one hand-back, never a value outside the
  limits, one loop at the end, control on.
- **A zone's thermometer renamed** in the entity registry (the rename follower's options write):
  carried, as a save.

Negative: the stop (I23.5.6 b):

- **Held routes:** an ESPHome-style held entity, a held heating switch on an expiring setpoint
  (EMS-ESP's options with a heating switch picked as held), a value hand-back, a switch hand-back,
  the relay — the save hands back as today (the whole hand-back, the relay's rest state),
  journaled `handed_back`.
- **The device's timeout** on a picked entity: nothing stored, empty, 5 min, 61 (hand-edited),
  text — the hand-back.
- **The route changed by a save the flow would refuse** (written with `async_update_entry`): another
  gateway id, MQTT top or node, write path, setpoint entity, read-back, connection, write type or
  device's timeout — the old run hands back through the old route at the unload; the new run takes
  control afresh; nothing goes to the new route before the old one is handed back.
- **A write target renamed** in the entity registry (the setpoint entity, or the gateway's
  read-back): the old run hands back through the new ID (`rename_entity` has moved it), journaled
  `handed_back`; no carry.
- **The topology or the thermostat answer changed** (the flow allows it): the hand-back.
- **Control switched off in the same save:** handed back at once, before the reload; the new run
  starts off and writes nothing.
- **Control taken out of the options, or "Monitoring only":** the hand-back at the unload.
- **Saved options with a blocker** (VT's helper removed, a contradictory topology) **or unreadable:**
  the hand-back at the unload; the setup's own reports as today.
- **A hand-back already owed** (the gateway's read-back unavailable): no carry, the stop's attempt,
  the persistent issue, as today.
- **The read-back showing another value** at the save (the override lapsed in the simulator, or a
  third value): the hand-back.
- **The last setpoint write failed** (the step before the save): the hand-back.
- **A latch** (another controller) **or an internal error:** the hand-back; the latch kept.
- **Last command "off"** (D4): the whole hand-back with `CH=1`; no `CH=0` left.
- **A legacy cap in force** (the stored flag): the hand-back and the cap's release as today.
- **A mixing drive holding its entity:** the whole hand-back, the mixing drives' included.
- **The control store failing:** no carry, the hand-back.
- **A step running when the stop begins** (a service that hangs): cancelled, no carry, the
  hand-back.
- **The final keep-alive fails** (the gateway's read-back unavailable at the stop): the hand-back,
  owed and shown as today.
- **The final keep-alive fails slowly** (the setpoint service hangs to `STOP_WRITE_TIMEOUT_S`): the
  fallback hand-back still writes within the remaining budget; a fallback cut by `STOP_BUDGET_S`
  stays owed with its issue, as today.
- **The store write after the final keep-alive fails:** the hand-back within the same budget.

Negative: races (I23.5.6 b):

- **Home Assistant stopping during the save** — the real `hass.async_stop()` order driven after a
  save (Stage 1's shutdown jobs while the state is still `running`, fact 4): the shutdown job hands
  back whole whether it runs before the unload's stop or while the reload waits for the lock; the
  unload's stop afterwards finds the unit stopped and carries nothing; no carry left in memory; the
  journal reads `handed_back`.
- **A disable racing a save** (the save's reload waiting for `setup_lock`, the disable set
  meanwhile; and the disable holding the lock first): the hand-back; no carry in memory; the entry
  disabled, no setup.
- **A removal racing a save** (the removal holding `setup_lock` first; and after the save's
  request): the hand-back in the removal's unload; `async_remove_entry`'s issue as today where a
  debt stays.
- **A manual reload racing a save** (`async_reload` holding the lock first): its unload hands back;
  the save's reload then unloads a run that never carried.
- **The listener's request with the lock held** (a setup retry holding it): no request made; the
  hand-back.

Negative: the new run (I23.5.6 c):

- **Home Assistant stopping after the carry, before the new run:** nothing more written; the store
  holds the boiler; at the next start the owed hand-back first where the control section changed,
  decision 3's restore where it did not.
- **The new setup fails after the unit is built** (a platform's forward raises): the hand-back made
  whole — `CS=<lowest>`, `CH=1`, `CS=0` on a gateway; the lowest, then the timeout, on EMS-ESP —,
  its issues as today, SB-10's issue where it stops heating, no loop left.
- **The new setup fails before the unit is built** (the control store unreadable): nothing written;
  the simulator's override lapses within 60 s (stand-alone: heating stops); the persistent
  "hand-back owed" and SB-10's issues raised; a setup ten minutes later does not use the carry.
- **The old entry's unload fails after a carry** — `async_unload_platforms` returns `False`; and it
  raises: the carry dropped, nothing written, the persistent "hand-back owed" issue raised, no loop
  left; the simulator's override lapses within the window.
- **The whole hand-back on each path** (R3.5), on EMS-ESP's options and on a gateway, each with the
  carry fresh: a blocker at the new run's start (the gateway's integration disabled meanwhile, VT's
  helper unavailable) — the restore refused, the owed hand-back at the setup writes the lowest on
  EMS-ESP, `CS=<lowest>`, `CH=1`, `CS=0` on a gateway, S-10's issue where it stops heating; the
  restore that gives way (a latch set before its first write); the new run's stop before its first
  write (Home Assistant stops); control switched off by an automation during the reload (O1's
  hand-over) — the new run starts off and makes the whole hand-back; nothing else written.
- **The whole hand-back past the window:** the restore gives way after `W` (its write target
  unavailable until then): on EMS-ESP the lowest is not written (the device lapsed by itself); the
  debt judged as after a restart.
- **A first attempt of the whole hand-back that fails** (the write raises): the next attempt writes
  every part again; once one went out whole, a later retry leaves the timeout setpoint out.
- **Mixed-up carries:** a carry of another entry, one whose route differs from the options now, one
  with a negative, NaN or infinite time (injected): not taken; the owed hand-back first, whole where
  the carry was fresh.
- **The wall clock set back or forward** between the unload and the setup: no effect (the carry runs
  on the monotonic clock).
- **A manual reload** (`async_reload`): the hand-back as today (D1); today's tests unchanged.
- **The texts:** the options menu's sentence, EN and PL, with key parity.

Negative: the lapse (I23.5.6 c):

- **A reload slower than the window** (the new setup held back 70 s, the simulator's clock advanced):
  the override lapses at 60 s — stand-alone, heating stops once; on EMS-ESP's options the boiler
  goes to its panel's temperature —; the carry is not taken (D2); with the control section changed,
  the owed hand-back then a new session; unchanged, decision 3's restore. Control taken up cleanly:
  no latch for another controller, no lost command counted, no "hand-back failed" alarm, no "hand-back
  owed" issue after the start grace, one loop.
- **The forward held between taking the carry and the first write** (the platforms' setup delayed
  past `W`, or the write target unavailable past `W` while the restore waits), the control section
  changed by the save: the restore gives way at its first step past `W`; the owed hand-back, then a
  new session; nothing of the new options written before the hand-back. The same with the control
  section unchanged: decision 3's restore as after a restart.
- **The last keep-alive old at the save** (the save made just before a keep-alive was due, `t0` 39 s
  before the stop): the window ends 11 s after the stop — a setup held back 15 s does not carry.

## J4

Named from the runner's code (`devenv/j4/*.py`). Written by the main session in I23.5.8 (no
subagent role writes `devenv/j4/`); their names are checked against the runner when written.

- **S3 (new, the stand-alone instance, `--config standalone`):** the rooms call, control on, the
  boiler heating under control (as S1 waits for it, `paths.py:1396-1414`); a settings save that
  changes one option outside the route through `options_walk` (`paths.py:88-115`), put back at the
  end. The proof, polled every second through the 90 s after the save: the override held
  (`r.override()`, `run.py:187-188`) at every poll; no `("setpoint", 0)` among the simulator's
  commands since the save (`r.cmds`, `run.py:190-191`, as `sidebar.py:47-66` checks); the journal
  since the save (`r.journal`, `run.py:181-185`) holds the new kind and `took_over` and no
  `handed_back`; Control on, its state not `handed_back`. The time from the save to each setpoint
  command in those 90 s is logged (the final keep-alive, then the new run's first write — A1's
  measure). `binary_sensor.boiler_sim_ch_active` is logged as a note only: the simulator's flag is
  "demand and not hot water" (`sim/custom_components/boiler_sim/binary_sensor.py:20`), so it also
  drops for hot water or control's own "off". The simulator lapses `CS` at 60 s and stops a
  stand-alone boiler without it (`sim/custom_components/boiler_sim/simulation.py:104, 164, 188,
  383-394`), so a missed carry shows in `r.override()`.
- **B7 (new, the gateway instance with the OpenTherm thermostat):** the same with `r.options`
  (`run.py:201-228`) changing the curve's slope, with the same proof and the same log.
- **The entity instance (held, value hand-back, `setup_instance.py:560-568`):** the same save hands
  back as before — `("setpoint", 0.0)` among `entity_cmds` (`paths.py:61`), journaled
  `handed_back` (a new scenario, or a check added to one that already saves there).
- **Unchanged and still passing:** B1 and B5 (a manual reload hands back, D1), S1 (control
  switched off hands back on a stand-alone gateway), B2 (disabling the entry hands back), B3/B6
  (restarts).
- **EMS-ESP:** the bench has no EMS-ESP instance under control (N11 only reads), so no scenario can
  bring EMS-ESP's carry about; the in-process tests above cover it, and the pull request's "J4
  impact" says so.

## Docs to change (EN and PL alike)

- **`docs/en/specification/scope.md`** and its Polish twin, with the one exception — a settings
  save while control heats through a route whose setpoint lapses by itself, the next run taking it
  up within the lapse — and what follows if it does not (the table above, "heating stops" for a
  stand-alone gateway): §3 principle 11's "hand-back on every exit" (`scope.md:93-96`); §5's safe
  hand-back (`scope.md:279-289`) and the gateway topology's "Hand-back stops the plugin's heating
  demand" (`scope.md:562-566`); §7's "Every exit — unload, reload, …" and "A session"
  (`scope.md:1217-1225`); §11's answer 10 ("every options save but the level reloads the entry,
  which hands back", `scope.md:2011-2013`).
- **`README.md`** ("a safe hand-back to the boiler's own control on every exit", `README.md:66-68`)
  and **`README.pl.md`** (`README.pl.md:70-72`): the exception in a few words.
- **The user guide** (`docs/en/user-guide/user-guide.md` and PL): §3 "Changing settings later"
  (`user-guide.md:249-253`); §5.2 "What hand-back means" — its list of exits, and the stand-alone
  paragraph corrected (`user-guide.md:1830-1838`): every gateway hand-back sends `CS=<lowest>`,
  `CH=1`, `CS=0` (fact 12), so the plugin leaves no "heating off" behind at a hand-back; what a
  gateway keeps is a `CH=0` some other controller left; §5.8 EMS-ESP; §6.1 "The safe hand-back"
  (its list, `user-guide.md:2008-2016`); §4.12's journal list (the new entry); the entity names as
  item 3 ("Experimental" removed) leaves them.
- **`docs/en/technical/technical.md`** and PL: "hands the boiler back on every exit"
  (`technical.md:29`), the control unit's "the hand-back on every exit" (`technical.md:469`),
  "Reload" (`technical.md:734-738`) and the journal's kinds.
- **`docs/en/testing/test-environment.md`** and PL: S3, B7 and the entity instance's check.
- **`CHANGELOG.md` [Unreleased]**, in the owner's format: Changed — "Settings save: …"; Fixed — the
  user guide's stand-alone gateway paragraph is a docs fix and stays out of the changelog.
- **`docs/en/development/plan.md`** and PL: this plan listed beside `plan-0.2.5.md`.
- Not changed: `plan-0.2.md` (K4) and every other plan or review — history.

## Out of scope

- A reload from Home Assistant's integrations page, a disable or a removal (D1, option b), Home
  Assistant's restarts (decision 3 as it is) and VT's reloads (P-105).
- ESPHome, held or unknown entities, a held heating switch, a value or switch hand-back, the relay,
  a held mixing valve: their hand-back stays.
- The modulation cap's legacy release code (W18, item 5: its condition R1.5 goes with it).
- What the options flow lets a user change while control holds the boiler (PB-09 stays).
- Keeping the comfort correction through a reload (not offered in this version, I22).
- Showing a carry anywhere but the journal and the log (diagnostics, the page's cards).
- A reload whose new run starts after Home Assistant's Stage 1 began: its shutdown job is not run
  (fact 4) — today's matter as much as this item's; not changed here.
- The user guide §5.2 beyond correcting that paragraph, if the main session finds more.
