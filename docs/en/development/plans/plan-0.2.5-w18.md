# Plan 0.2.5, item 5 (W18) — The legacy modulation-cap release code goes

Status: planned 2026-12-16, not started. Built only at the owner's word, through the flow of
`CLAUDE.md` ("Building a step with subagents"), on its own branch with one pull request to `dev`.
Two decisions wait for the owner (W18-D1, W18-D2 🔒); both hold up W18.1. Revised the same day
after an independent critique (P-19's rename following, the warning's text per route, the J4
runner's clean-up). The change removes writes from the hand-back and the stop: it is **on the
control path**, not control-neutral, and its J4 is Y1 and Y2. Its coder runs on Opus
(`CLAUDE.local.md`), and its critique and negative tests come before the merge. History once
built: only the ✅ of a finished step is added.

**Approved by the owner on 2026-12-16:** W18-D1 (a), W18-D2 (b).

## Where this comes from

- [`plan-0.2.5.md`](plan-0.2.5.md), item 5; [`plan-0.3.md`](plan-0.3.md), W18; first agreed in
  [`plan-device-templates-2.md`](plan-device-templates-2.md) (open point 5: the release "goes at
  0.3, … after a beta in which no entry still owes a release").
- The cap (I13.7) existed only in 0.2.3-beta.1, opt-in; I14.3 removed it for good (the owner,
  2026-11-29) and kept only its **release**: at the first start after an upgrade, control clears a
  cap an earlier version may have left — the gateway's `MM=` (`set_max_modulation` −1, or the
  firmware's `maxmodulation` "-") or the cap's number entity set back to 100 % — read back where
  it can be, with a repair issue after 2 minutes.
- The literature check of 2026-12-15 (`research/2026-12-15-0.2.5-literature-check.md` §2.5): the
  OTGW's `MM=` never lapses (PIC 6.6), ESPHome's maximum modulation is held, EMS-ESP's
  `selburnpow` lapses within about a minute; the plan "should test or state how 'no entry owes a
  release' is known". Raw notes for this plan: `research/2026-12-16-0.2.5-small-plans-findings.md`.

No value or rule of control is set: nothing here needs a new source.

## What the release plan says (2026-12-15)

1. The release code goes: `modulation_cap.py` and parts of seven modules.
2. An install of 0.2.3-beta.1 with the cap on that skips every later version would keep the cap
   on the boiler. The upgrade note says: "from 0.2.3-beta.1, install 0.2.4 first".
3. Old stores and options must still load. Tests: the in-process upgrade tests.

## Facts

Verified on `dev` 57a9af3e unless marked; Home Assistant in its 2026.11.3 code in `.venv`.

### The release code — goes

| Where | What |
|---|---|
| `custom_components/vtherm_smart_boiler/modulation_cap.py` (221 lines) | `CapUnit`, `CapStatus`, `CAP_RETRY_S`, `CAP_WRITE_FAILED`, `CAP_NOT_SHOWN`, `NOT_RELEASED_ISSUE`, `CapWriterFactory` |
| `core/modulation_cap.py` (25 lines) | `RELEASED_PCT`, `READ_BACK_TOLERANCE_PCT`, `READ_BACK_WAIT_S`, `read_back_shows` |
| `transport/writers.py` | the module docstring's cap paragraph (`:42`, `:44-50`); the import of `RELEASED_PCT` (`:92`); `OTGW_CAP_SERVICES`, `OTGW_CAP_CLEAR`, `MQTT_CAP_CLEAR` (`:123-126`); `cap_services` and its share in `writer_services` (`:348-363`); the cap entity in `writer_entities` (`:406-407`); a docstring sentence (`:704-705`); `CapWriter`, `OpenthermGwCapWriter`, `OtgwMqttCapWriter`, `EntityCapWriter`, `make_cap_writer` (`:1062-1194`); the import of `cap_target` (`:74`). `_GatewayWriter`'s default `reachable_by_read_back=True` (`:708`) was used only by the two cap writers (`:1086`, `:1117`); the gateway writers pass their file's value (`:770`, `:855`) |
| `control.py` | the imports (`:303`, `:324`); `ControlStatus.modulation_cap_state` (`:933-935`); `cap_writer_factory` and `self._cap` (`:1001`, `:1006-1008`, `:1019`, `:1580`); the flag stored (`:1395-1397`) and carried from the earlier unit (`:1416-1417`); read at restore (`:1525-1526`); cleared for another route (`:1595`); `_async_follow_cap` and its call (`:2499`, `:2609-2615`); the status (`:2575`); the release of a unit left only to hand back (`:2642`); the earlier unit kept for its cap (`:2668`, `or earlier._cap.in_force`); the release with each hand-back (`:4097`) and at a stop (`:5036-5043`, the `try … finally` and `_async_release_cap`) |
| `control_config.py` | `MODULATION_CAP_ENTITY` (`:236-239`) and its place in `ENTITY_KEYS` (`:1209-1213`, see "P-19 still follows the cap's entity" below); `ControlOptions.modulation_cap_entity` (`:1420-1422`) and its place in `entities` (`:1453`); its parse (`:2267-2269`); `cap_target` (`:2279-2292`); its place among the roles a read-back may not share (`:2999`) |
| `config_flow.py` | `MODULATION_CAP_ENTITY` in the imports (`:133`) and in `CONTROL_ENTITY_KEYS` (`:3772`) |
| `sensor.py` | `_cap` and its share in Control state's attributes (`:965`, `:1028-1032`) |
| `translations/en.json`, `pl.json` | `entity.sensor.control_state.state_attributes.modulation_cap_state` (en `:1868-1874`); `issues.modulation_cap_not_released` (en `:3784-3787`) — kept, reworded, if W18-D2 (b) |

About 450 lines of code with their comments (the release plan's "about 350" counted less).

### Stays — so old options and stores still load

- The entry migration to minor version 26 (`__init__.py:469-470`, `:629-641`) and
  `MODULATION_CAP_REMOVED` (`control_config.py:240`): an entry from 0.2.3-beta.1 (minor 25) still
  loses the cap's tick and value on the way to the current minor (34). The J4 runner holds the
  constant against its own (`tests/integration/test_j4_upgrade.py:93`).
- `without_modulation_cap` inside `section_as_migrated` (`control_config.py:1734-1756`): the
  options a stored session took the boiler with (`taken_with`), which no migration reaches, read
  as the migrations leave them, so the restore after the upgrade compares like with like
  (`control.py:1614`: `self._taken_with != self._raw` refuses decision 3's restore).
- The stored control section's other keys are read one by one (`parse_control`); a key no reader
  asks for is left alone, without a warning (`_ignore_unknown`, `config.py:108-111`, serves only
  the signals and the parameters). The control store is read field by field (`control.py`
  `restore`); its `stored()` builds a fresh dict (`:1331-1420`), so a key it no longer writes
  disappears at the next save.
- `hand_back_route` (`control_config.py:972-986`) never included the cap's entity: whether a
  hand-back goes through the options the boiler was taken with does not change.
- `sim/`: the simulator's gateway keeps taking `MM=` (`sim/simulator.py:171-173`, `:328-330`;
  `sim/custom_components/boiler_sim/simulation.py:509-527`, `__init__.py:362-367`;
  `sim/custom_components/opentherm_gw/__init__.py:152-185`). It models the device, which takes
  `MM=` from anything; J4 and the in-process runner record it (`devenv/j4/lib.py:62`,
  `tests/integration/j4_inprocess.py:39`), which is what lets a test see that the plugin never
  sends one.

### P-19 still follows the cap's entity

- `ENTITY_KEYS` (`control_config.py:1209-1213`) lists `MODULATION_CAP_ENTITY` among the control
  section's entities. It drives P-19 (follow a rename, report a removal): `map_control_entities`
  (`control_config.py:1458-1469`) is what `config.named_entities` / `rename_entity`
  (`config.py:619-665`), the unit's `named_entities` and `rename_entity` (`control.py:1270-1300`,
  `rename_in_control`, the stored `taken_with` included) and so `_follow_entities` /
  `_follow_renames` (`__init__.py:1621`, `:1762`) go through.
- So, while a stored `modulation_cap_entity` stays (W18-D1 (a)): a rename of that entity in Home
  Assistant changes the options, `_follow_renames` saves them (`__init__.py:1785-1786`), the save
  reloads the entry, and the unload hands back (`control.py:5028-5029`, "unload, stop, error"; on
  a stand-alone gateway, heating stops until
  control takes the boiler again) — for a field nothing reads; a removal raises an
  `entity_removed` repair (`_report_removed`) for a field no form shows.
- Taking it out of `ENTITY_KEYS` holds whatever W18-D1's answer: the options and the stored
  `taken_with` keep the same old value, so the restore's comparison `self._taken_with !=
  self._raw` (`control.py:1614`; `taken_with` written as `dict(self._raw)`, `:1354`) is still
  equal. An `entity_removed_<entry>_<cap entity>` issue 0.2.4 may have raised goes at the next
  setup: `_clear_removed_issues` (`__init__.py:1818-1833`) deletes a removal issue whose entity
  the options no longer name.

### No other cap or `MM=` depends on it

- `grep` over `custom_components/` (Python, YAML and JSON, the device files included) for
  `set_max_modulation`, `maxmodulation`, `MM=`, `selburnpow`, `max_modulation`, `cap_target`,
  `cap_services`, `make_cap_writer`, `CapWriter`: every hit is in the code listed above. The
  setpoint's writers, the hand-back's steps (`writer.hand_back`), the keep-alive and the
  connection check send none of them. `opentherm_gw`'s own clean-up sends `CS=0`, not `MM=`
  (`CLAUDE.md`, "Verified facts").
- "Cap" elsewhere in the code means other things and stays: the water's caps (`install_cap`,
  `core/limits.py`), a write's time cap (`write_timeout_s`), the duty cap of VT.
- `allowed_services` (the control entity's attribute) is `writer_services(options)`: it loses
  `opentherm_gw.set_max_modulation` on that path, and the entity path's cap entity's `set_value`
  where its domain differs from the setpoint's (`tests/integration/test_control.py:2115-2121`
  asserts the gateway's three today).
- The stop: the release ran in the same shutdown job as the stop's hand-back (`:5036-5043`), under
  Home Assistant's shared 20 s limit (`CLAUDE.md`, "Verified facts"); one write fewer there.

### Who may still owe a release

- The store's flag `modulation_cap_in_force` came with I13.7 (442411ed, 2026-11-26), before
  0.2.3-beta.1: beta.1 set it while a cap was applied and cleared it once released. A later
  version clears it once its release is done (`modulation_cap.py` `_forget`).
- So a release is owed only where the last version that ran was 0.2.3-beta.1 with the cap applied
  at an unclean stop, or a later version whose release had not gone through yet. On the test
  instances and the author's boiler later versions ran (inferred from the release history and the
  README's "has run the author's boiler since 2026-12-08", not read from their stores); on any
  other installation it cannot be known. HACS offers a user the newest release, not 0.2.4, so the
  likely path of such an install is straight from beta.1 to 0.2.5.
- Home Assistant (`helpers/issue_registry.py:509-540`): a non-persistent issue (as
  `modulation_cap_not_released` is today) comes back inactive after a restart, so one 0.2.4 left
  is gone after the update's restart; a persistent one comes back active until deleted or ignored.
  The plugin already raises one-time persistent warnings at a migration (`__init__.py:1006-1016`,
  the VT settings moved).

- HACS lets a user pick a release of an installed repository: its menu, "Redownload", then the
  version in "Select version" (HACS's FAQ, <https://experimental.hacs.xyz/docs/faq/select_version>,
  read 2026-12-16; menu labels may differ between HACS versions); an integration needs a restart
  after. The upgrade note relies on it.
- The cap's lapse by route, as the release code knows it today: an entity whose values lapse
  (entity path with write type `expiring`, e.g. EMS-ESP's `selburnpow`) drops a cap by itself
  within about a minute once it is no longer written, so the release code counts it released after
  one write (`modulation_cap.py:89-93`, `_lapses`); the OTGW's `MM=` never lapses and is held until
  a PIC reset (`research/2026-12-15-0.2.5-literature-check.md` §2.5, PIC asm 4752-4765), and the
  OTGW firmware resets the PIC when its ESP boots (`CLAUDE.md`, "Verified facts"); ESPHome's
  maximum modulation is held. A relay path never had a cap (`cap_services(relay)` is empty,
  `tests/integration/test_writers.py:1552`).
- Home Assistant keeps an ignored issue ignored when it is created again: `async_get_or_create`
  replaces an existing issue's fields but not its `dismissed_version`
  (`helpers/issue_registry.py:321-334`, 2026.11.3). The J4 runner's `issues()` leaves dismissed
  issues out (`devenv/j4/lib.py:153-159`).

### Tests that hold the release today

| Test | What becomes of it |
|---|---|
| `tests/integration/test_modulation_cap.py` (188 lines), `tests/core/test_modulation_cap.py` (22) | removed with the code |
| `tests/integration/test_writers.py:1473-1565` (the section from its heading, `CAP_ENTITY_PATH` at `:1476`; the cap writers, `cap_services`, `make_cap_writer`) | removed; one negative test added (below) |
| `tests/integration/test_writers_from_files.py` (imports `OTGW_CAP_SERVICES`, `:25`) | the import goes; `:65` asserts `writer_services(control) == commands`; `:130` asserts `writer_services(control) == frozenset()` — negative: a gateway whose file gives no commands offers no service at all |
| `tests/integration/test_control.py:2115-2121` | `allowed_services` without `set_max_modulation` |
| `tests/integration/test_control.py:15264-15356` (`record_cap`, `cap_state`, the release at the start, a held cap released until its entity shows it) | replaced by the negative tests below |
| `tests/test_control_config.py:26` (imports `cap_target`), `:3295-3323` | the import goes; `stale == bare` kept for the old tick and value; `cap_target` and `modulation_cap_entity` go; a stored `modulation_cap_entity` parses to the same options as none |
| `tests/test_control_config.py:3379`, `:3390` (a hot-water clash) and `:3454` (a read-back's roles) | the `modulation_cap` cases removed |
| `tests/integration/test_connections_record.py:72`, `:186`, `:789-792` and `connections_record.json` | the cap's part removed; the record regenerated on purpose (`SB_RECORD_CONNECTIONS=1`, the file's own rule); its diff drops only `cap_services` and `cap_release` |
| `tests/test_fixed_values.py:20`, `:48`, `:184-186` | the two cap values removed |
| `tests/test_vt_boundary.py:204` (`CapUnit._read_back` among the allowed state reads) | removed |
| `tests/integration/test_config_flow.py:8138-8157` (the old cap keys neither offered nor lost at the simple level) | kept: they hold old stored keys |
| `tests/integration/test_setup.py:1252-1254` (minor 25 with the tick, migrated) | kept |
| `tests/integration/test_upgrade_negatives.py:227` (`"modulation_cap": "x"` in a broken store) | kept |
| `tests/integration/test_j4_upgrade.py` (Y1 and Y2 in-process, through `devenv/j4/upgrade.py`) | kept; fails between W18.1 and W18.3 (Y1 still checks `("max_modulation", CAP_CLEARED)`, `devenv/j4/upgrade.py:138`), passes once Y1 is changed: W18.3's proof, not W18.2's |
| `tests/sim/test_simulation.py:134-147`, `tests/integration/test_boiler_sim.py:139`, `:224-228`, `:611` (the simulator's `MM=`) | kept: the simulator keeps it |

### J4

`devenv/j4/upgrade.py` Y1 starts the plugin from a beta.1 store that holds the boiler with
`modulation_cap_in_force` (`devenv/j4/upgrade_stores.py:193-201`) and checks
`("max_modulation", −1)` among the commands (`upgrade.py:33`, `:120-138`). After W18 that check
fails: Y1 must change with this item (W18.3). The release plan's "J4: none" does not hold.
Y1's clean-up, `_restore` (`upgrade.py:98-107`), calls the test-only `j4_faults.restore_entry`
(`sim/custom_components/j4_faults/__init__.py:149-163`), which puts the entry's options and minor
back and removes leftover entities but deletes no issue: with W18-D2 (b), the persistent warning
Y1 brings about would stay on the test instance, and, ignored instead, would stay ignored at the
next Y1 run (above), whose check "the warning is up" would then fail. The in-process runner sets
up the same `j4_faults` (`tests/integration/j4_inprocess.py:305`).

## For the owner

- **W18-D1 🔒 The stored `modulation_cap_entity`.** On the entity path the I14.3 migration kept
  the cap's number entity in the options, so the release could reach it.
  (a) *Recommended:* left stored, read by nothing. Nothing changes in what is stored, the restore
  after the upgrade compares the same options it took the boiler with, and a return to 0.2.4 still
  finds its key. (b) A migration to minor version 35 removes it; `section_as_migrated` must then
  remove it from a stored `taken_with` too, or the first restart after the upgrade refuses
  decision 3's restore and hands back first (on a stand-alone gateway, heating stops until control
  resumes); the J4 runner's `CURRENT_MINOR` and its migrated-options checks move to 35. (b) tidies
  the stored options at the cost of one more migration on the restart path. Either way the key
  leaves `ENTITY_KEYS` (W18.1), so P-19 no longer follows it.
- **W18-D2 🔒 A store that still says a cap may be in force.** (a) Ignored: the release plan's
  upgrade note is the only remedy. (b) *Recommended:* nothing is written to the boiler, but where
  the control store's `modulation_cap_in_force` reads as set (any value but a clear "no", as the
  plugin reads its flags, `const.py:179-181`) **and the cap could still be there**, control raises
  once a persistent warning in Repairs, issue id `modulation_cap_not_released_<entry>`. Which
  text goes by the write path of the options of the unit that holds the flag (the earlier unit's,
  the options the boiler was taken with, where a route change left one, `control.py:1414-1417`,
  `:1595`):
  - **an OTGW** (`opentherm_gw`, `otgw_mqtt`): translation key `modulation_cap_not_released`
    (kept, reworded): "An earlier version (0.2.3-beta.1) may have left a maximum-modulation
    override in the OpenTherm Gateway, and this version no longer removes it: the boiler may not
    reach its full power. Clear the gateway's override — in Home Assistant, the OpenTherm Gateway
    action "Set maximum modulation" with level −1 — or switch the gateway off and on again, which
    drops it. Do not set it to 100 %: that override never lapses and takes the place of a room
    thermostat's own maximum. Then ignore this message." (Clearing is what the release code does
    today, `writers.py:123-126`: level −1, or the firmware's non-numeric `MM=`.)
  - **an entity whose values lapse** (entity path, write type `expiring`, e.g. EMS-ESP's
    `selburnpow`): nothing — a cap there went by itself within about a minute (Facts).
  - **anything else** (entity path not expiring, e.g. ESPHome; a relay path; options that cannot
    be read): translation key `modulation_cap_not_released_device` (new): "An earlier version
    (0.2.3-beta.1) may have left a lower maximum modulation on the boiler or on the device that
    writes to it, and this version no longer removes it: the boiler may not reach its full power.
    Set the device's maximum modulation back to its own value, usually 100 %; on an OpenTherm
    Gateway, clear its override instead (100 % there never lapses). Then ignore this message."
  Each text has a title, "A modulation cap may still limit the boiler" (the current one). The flag
  is not stored again, so the warning comes once; it stays until the user ignores it or the entry
  is removed (`async_remove_entry` deletes it with the plugin's other issues). Why (b): who still
  owes a release cannot be known (above), HACS takes such an install straight to the newest
  version, and the cost of a cap left in place is a boiler short of power in the cold, which the
  user can undo once told. About 30 lines and two texts; the warning writes nothing to the boiler
  (W18 as a whole is still on the control path: it removes the release's writes from the hand-back
  and the stop).

## Steps

| Step | What | Who | Proof |
|---|---|---|---|
| **W18.1** ✅ | Remove the release code as listed above, keeping what "Stays" lists. Concretely: `modulation_cap.py` and `core/modulation_cap.py` deleted (`git rm`); in `control.py` the hand-back's writes (`:4097`), the stop's hand-back (`:5036-5043`: `_async_hand_back_owed_now` called directly, without `try … finally`; an exception still goes up as before) and the step (`:2499`) lose the release; a unit left only to hand back (`:2642`) and the earlier unit (`:2668`) wait only for the hand-back owed; `stored()` no longer writes the flag; `restore` reads it only as W18-D2 says. `writer_services` = the writers' own services. `_GatewayWriter`'s `reachable_by_read_back` without a default (both callers pass it). `ControlOptions` without `modulation_cap_entity`, and every place that named it, as W18-D1 says; whatever W18-D1's answer, `MODULATION_CAP_ENTITY` leaves `ENTITY_KEYS` (`control_config.py:1209-1213`), so P-19 neither follows a rename of the stored cap entity (no options save, no reload, no hand-back) nor reports its removal. For W18-D2 (b): at `restore`, a set flag raises the persistent warning (`is_persistent=True`, not fixable, severity warning, issue id `modulation_cap_not_released_<entry>`) only where the cap could still be there, its translation key by the write path of the options of the unit that holds the flag, as W18-D2 says (an OTGW: `modulation_cap_not_released`; an entity whose values lapse: none; anything else: `modulation_cap_not_released_device`), once per start that reads it; the English texts word for word as above (the Polish by the docs writer, W18.4); `async_remove_entry` (`__init__.py:1247-1283`) deletes `modulation_cap_not_released_<entry>` with the plugin's other issues. The Control state attribute `modulation_cap_state` and its texts go either way. Comments and docstrings that described the release (e.g. `control_config.py:1734-1741`, `writers.py:36-50`, `control.py:5029-5034`) say what is left | `sb-coder` (Opus) | `ruff check .`, `ruff format --check .`, `mypy`; W18.2's tests |
| **W18.2** ✅ | The tests (below), from this plan and not from W18.1's code: those "What becomes of it" removes or changes, and the new negative ones; `connections_record.json` regenerated on purpose | `sb-test-writer` | the core tests and the others pass, except `tests/integration/test_j4_upgrade.py`, which waits for W18.3 |
| **W18.3** ✅ | The main session (no subagent role writes `devenv/`): `devenv/j4/upgrade.py` Y1 — its check `("max_modulation", CAP_CLEARED) in c` becomes "no `max_modulation` command at all since the start" (`CAP_CLEARED` goes), and for W18-D2 (b) "the issue `modulation_cap_not_released_<entry>` is up", with the translation key `modulation_cap_not_released` (Y1 runs on `opentherm_gw`); Y2 (beta.2, no cap) checks that no `modulation_cap_not_released_<entry>` is up; its docstring and `upgrade_stores.py`'s comments (`:14-15`, `:95`, `:193`) say the cap is no longer released; for W18-D1 (b), `CURRENT_MINOR` 35 and the migrated-options checks. For W18-D2 (b), the clean-up deletes the warning — not ignores it, as an ignored issue stays ignored at the next Y1 run (Facts): the test-only `j4_faults.restore_entry` (`sim/custom_components/j4_faults/__init__.py:149-163`) deletes the plugin's `modulation_cap_not_released_<entry>` (`ir.async_delete_issue`) after putting the entry back, with a comment that it is the issue Y1 brings about. Then the full checks of `CLAUDE.md` | main session | `tests/integration/test_j4_upgrade.py` (Y1, Y2 in-process) and the full checks |
| **W18.4** ✅ | Docs, EN and PL (below), the warning texts' Polish wording; the changelog's two items, **Changed** and **Diagnostics** (the removed attribute `modulation_cap_state`) | `sb-docs-writer` | `sb-docs-critic` |
| **W18.5** ✅ | `plan-0.2.5.md` is merged history of the owner's decisions and not changed by this plan's writers, but two of its statements no longer hold: "Start here" step 2 ("Items 1–3 and 5–8 change nothing in control": item 5 removes writes from the hand-back and the stop) and item 5 ("about 350 lines"; "betas since then released any cap owed", which cannot be known; "J4: none", where Y1 and Y2 apply). The main session brings them in line, as the owner agrees, pointing to this plan | main session | the owner's word |

W18.1 and W18.2 run side by side once the owner has answered; W18.3 after both; W18.4 beside W18.3;
W18.5 before the pull request is opened. W18.1's coder is started on Opus (the `sb-coder`
definition names Sonnet; `CLAUDE.local.md`: Opus for changes on the control path).

## The tests

Where control is involved, each asserts the outcome at control's level: nothing written to the
boiler that was not written before, no crash, control as before.

**Nothing written for a cap, whatever is stored** (`tests/integration/`, the control rig with a
recorder of every call, as `record_cap` did):

- on `opentherm_gw`, the OTGW firmware over MQTT and the entity path, a store with
  `modulation_cap_in_force` set to `True`, `"x"`, `1`, `[]` (the cautious reading's "set"), and
  to `False`, `0`, `None` or absent: after the start and 10 minutes, with control off and then on,
  no `opentherm_gw.set_max_modulation`, no MQTT publish to a topic ending in `/maxmodulation`, no
  `set_value` on the stored cap entity; the setpoint's and the hand-back's writes exactly as with
  no flag at all (same calls, same order);
- the restore after such a start: decision 3's restore goes as it goes without the flag (the
  last command given again where its conditions hold) — the flag neither blocks nor delays it;
- a hand-back with the flag stored (control switched off; an alarm that hands back; the stop's
  hand-back in the shutdown job): the hand-back's calls only;
- a hand-back owed through the route the boiler was taken with (the earlier unit): let go as soon
  as nothing is owed, with the flag set in its stored state — it no longer waits for a release;
- the store saved after the start has no `modulation_cap_in_force`;
- `allowed_services` on `opentherm_gw` is the setpoint's and heating's services only; on the entity
  path with a stored `modulation_cap_entity` in another domain than the setpoint's, that domain's
  `set_value` is not among them; `writer_entities` never names the stored cap entity.

**P-19 no longer follows the stored cap entity** (`tests/integration/`, the entry with control on
and holding the boiler, a stored `modulation_cap_entity` on the entity path; both W18-D1 answers
where they apply):

- a rename of that entity in the entity registry: the entry's options are not saved (unchanged,
  the old id kept), no reload is scheduled, nothing is handed back (the rig's recorded calls hold
  no hand-back), and the stored `taken_with` keeps the old id;
- its removal from the registry: no `entity_removed_<entry>_<cap entity>` issue, and control goes
  on as before;
- after either, a restart: decision 3's restore is not refused — `taken_with` still equals the
  options (`control.py:1614`), the last command given again where its conditions hold;
- an `entity_removed_<entry>_<cap entity>` issue left by 0.2.4 is deleted at setup;
- positive, beside them: a rename of the setpoint's entity is still followed (options saved, one
  reload), so the change takes out the cap's key only.

**W18-D2 (b), the warning** (if chosen): a set flag (each value above) raises
`modulation_cap_not_released_<entry>`, persistent, warning, not fixable — on `opentherm_gw` and
`otgw_mqtt` with the translation key `modulation_cap_not_released`, on the entity path with a
write type that does not lapse and on the relay path with `modulation_cap_not_released_device`,
each text in English and Polish word for word, the gateway's text containing "−1" and "never
lapses"; negative: on the entity path with write type `expiring` a set flag raises nothing, and
nothing is written; a clear "no" or no flag raises nothing on any route; options that cannot be
read raise `modulation_cap_not_released_device` (the cautious side); with an earlier unit (the
boiler taken through a gateway, the options now on the entity path with `expiring`), the earlier
unit's gateway route decides: the gateway text; after a restart whose store no longer has the
flag, nothing new is raised; a unit left only to hand back does not raise it a second time; the
entry removed (`async_remove_entry`) with the warning up: the issue is gone.

**Old options and stores load** (`tests/test_control_config.py`, `tests/integration/`):

- options with the old tick and value (`modulation_cap`, `modulation_cap_pct`) parse to the same
  options and the same blockers as without (kept);
- options on the entity path with `modulation_cap_entity` — a number entity, an empty string,
  `None`, a number (`5`), the setpoint's own entity, a hot-water control — parse to the same
  options and the same blockers as without it: none of them blocks control or is written
  (W18-D1 (a)); for (b), the migration to 35 removes it and leaves every other key, and a stored
  `taken_with` holding it compares equal to the migrated options, so the restore is not refused;
- an entry at minor version 25 with the cap ticked migrates to the current minor and runs (kept,
  `test_setup.py`); a broken store with `"modulation_cap": "x"` (kept,
  `test_upgrade_negatives.py`);
- Y1 and Y2 in-process (`test_j4_upgrade.py`, W18.3's proof) pass with W18.3's runner: the
  hand-back the crashed beta.1 run owed goes first, and no `max_modulation` command follows; with
  W18-D2 (b), Y1 sees the warning up and leaves none behind (run twice in a row, both pass), Y2
  sees none.

**The record and the boundary lists:** the connections record differs only by the cap's entries,
and no recorded action calls `set_max_modulation` or publishes to `maxmodulation`;
`test_fixed_values.py`, `test_vt_boundary.py` (the allowed state reads) and P-76's every-key-used
test pass with the cap's entries and texts gone.

## J4

**Y1**, once `devenv/j4/upgrade.py` is changed (W18.3): it starts the plugin on the gateway
instance from a beta.1 store that holds the boiler with a cap in force, which is exactly the case
W18 changes, and checks that the owed hand-back goes first and that no `MM=` is sent (and, for
W18-D2 (b), that the warning is up, and its clean-up deletes it). Y2 (from beta.2, no cap) as a
check that nothing else moved and that no warning is up. The pull request's "J4 impact" names Y1
and Y2; started only by the owner. No scenario renames an entity the options name, so the P-19
change is covered by the in-process tests above.

## Docs to change

- `docs/en/user-guide/user-guide.md` §4.13 "The modulation cap (removed)" (l. 1625-1634) and its
  Polish twin (l. 1696-): the cap of the first beta is gone, and from this version the plugin no
  longer removes a cap an earlier version left; from 0.2.3-beta.1 with the cap on, install 0.2.4
  first, or undo the cap by hand, per route — on an OpenTherm Gateway, clear the gateway's
  maximum-modulation override (the OpenTherm Gateway action "Set maximum modulation" with level
  −1) or switch the gateway off and on again, never set it to 100 % (that override never lapses
  and takes the place of a room thermostat's own maximum); on another device, set its maximum
  modulation back to its own value, usually 100 %; an EMS-ESP whose values lapse needs nothing
  (with W18-D2 (b): a warning in Repairs says so, in the same words). The heading and its anchor
  stay (other rows link to it).
- The Repairs table, EN l. 2415, PL l. 2515: for W18-D2 (a) the row goes; for (b) it says what the
  new texts say, per route as above ("the plugin no longer removes it; on an OpenTherm Gateway
  clear its override, elsewhere set it back to the device's own value, usually 100 %"), not
  "keeps trying every minute".
- Control state's row, EN l. 2518, PL l. 2619: the mention of the cap's release goes.
- "Updating from 0.2.3-beta.1" (EN l. 101-103, PL l. 112-): "From 0.2.3-beta.1 with the
  modulation cap on, install 0.2.4 first and let it run a few minutes, until no repair about the
  modulation cap is shown; then update to this version." With how to pick 0.2.4 in HACS: the
  repository's menu, "Redownload", the version under "Select version", then restart Home
  Assistant (Facts).
- The translations' Polish wording of both warning texts (W18-D2 (b)), plain, as the English.
- `docs/en/specification/scope.md:1095-1099`, `docs/pl/specification/scope.md:1147-1151`: the cap is
  gone; from 0.2.5 a cap an earlier version left is no longer released (and, for (b), a warning
  says so).
- `CHANGELOG.md`, `[Unreleased]`, in the owner's format ("Topic: what it does now … Before, …",
  no pull request numbers or step codes, attributes in backticks), two items:
  - **Changed**: "Modulation cap: the plugin no longer removes a cap the first beta (0.2.3-beta.1)
    may have left in the boiler; from 0.2.3-beta.1 with the cap on, install 0.2.4 first and let it
    run a few minutes [, or follow the warning in Repairs]. Before, control removed such a cap at
    its first start, through the gateway or the cap's number entity."
  - **Diagnostics**: "Control state: the attribute `modulation_cap_state` is gone. Before, it showed
    whether a cap an earlier version left was being released."
- `docs/en/development/plan.md`, `docs/pl/development/plan.md`: this step plan listed beside
  `plan-0.2.5.md`.
- The release's upgrade note (item 10 of `plan-0.2.5.md`) carries "From 0.2.3-beta.1, install
  0.2.4 first and let it run a few minutes, until no repair about the modulation cap is shown",
  with HACS's "Redownload" → "Select version"; written at the release's preparation.
- Not changed: `docs/en/specification/literature.md:90-94` (why the cap was once built: history of
  a source's use); plans, reviews, dated reports.

## Out of scope

- The simulator's `MM=` (it models the device).
- The minor-26 migration and `section_as_migrated`'s removal of the old tick and value.
- Any new modulation feature: the cap stays removed (the owner, 2026-11-29, I14 decision 4).
- A check of which real installations still owe a release (not knowable from here).
