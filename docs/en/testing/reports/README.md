[Polska wersja](../../../pl/testing/reports/README.md)

# Test reports

Status: current.

Every release carries a report of the tests its version passed: `docs/en/testing/reports/<version>.md`
(the user's decision, 2026-10-08). Until the version is named (`docs/en/development/plans/plan-0.2.md`, K4 and K5)
the report being written is `unreleased.md`. It is renamed to the version after the release, by the
bookkeeping in `qas` (documents only), not before it. A beta or a release candidate (`-beta.N`,
`-rc.N`) keeps `unreleased.md`; only the regular release is filed so.

Each version also gets one plain-language report beside it, `<date>-test-report.md`, named after
its first test run: what was tested, the results by area, the problems found and the decisions
they need, in simple words for a reader who does not know the code (the user's request,
2026-10-11). Every later run of the same version is added to that report, not written as a new one
(the owner, 2026-12-22; before, each run had its own).

Every test report is in English only, the one in work too (the owner, 2026-12-20): it is
[`unreleased.md`](unreleased.md). A report of a released version is history: it is kept as it was
written and not changed again. Of the Polish reports, 0.2.3's is a short page that says what the
report holds, and those of 0.2.4 to 0.2.7 keep the Polish text they had; no more are added.

## What a report holds

1. **Version and code** — the version, the commit tested, the dates.
2. **Environment** — Home Assistant (the version the plugin is built on and the oldest
   supported), Versatile Thermostat, SmartPI, the `vtherm_api` Home Assistant installed, Python.
3. **Automated tests** — the counts of the core tests (without Home Assistant) and of the
   others, the expected failures and why, lint and types, the CI runs, among them the run in
   which this code passed the full set.
4. **J4 in the test Home Assistant** — every scenario with its identifier, what it checks, the
   result, the date and the evidence (what was written to the boiler, the states and alarms
   seen); the runs reviewed by hand, with why.
5. **The starts criterion** — starts per hour and room temperatures of its four runs, the ratio
   against the criterion and the in-process figures.
6. **Not run, and why** — scenarios a real Home Assistant cannot reach, or left for later.
7. **Findings and known limits** — what the runs found, with its follow-up.

## How the J4 part is made

The test Home Assistant is the dedicated test LXC (`docs/en/testing/test-environment.md`). Its
instances are deployed with `scripts/deploy_test.sh --instance N [--config NAME]` and set up as
section 4 of `docs/en/testing/test-environment.md` says. The report names the commit tested and
the VT and SmartPI versions from the deploy's record (`COMMIT`, `VT`, `SMARTPI`, and the newest
releases seen, `VT_NEWEST` and `SMARTPI_NEWEST`). The runner only checks the commit: it refuses
to run where the record does not name a commit from GitHub. With `--own-vt` the record says `own`
for VT and SmartPI, and the report says where it read the instance's versions. The scenarios run
with the runner in `devenv/j4/`.
A run is started as `HA_INSTANCE=N scripts/env.sh python devenv/j4/<script>.py ID...`, with the
scenario identifiers after the script's name (`run.py B1 C2`); `HA_INSTANCE` picks the instance
(1 if it is not set). A long run (`run.py L1`, hours set by `J4_HOURS`) outlasts a background
command's two hours and runs detached.

Each scenario starts and ends from a clean state — control off and handed back, the
simulator's faults cleared, the zones heating at their targets — and checks what the in-process
acceptance test of the same scenario checks (`tests/integration/test_acceptance.py`): the
plugin's states, alarms and repair issues, and every command sent to the gateway, captured live
over Home Assistant's WebSocket. Its results, with the evidence, are appended to
`research/<date>-j4-results.md` (git-ignored; `RESULTS` in `devenv/j4/run.py`), or to the file
that the environment variable `J4_RESULTS` names; the report takes them from there. The runner
reads where to connect from `devenv/local.env` only.

## The runner's scripts

They are in `devenv/j4/`. The scripts that run scenarios build on `run.py` and write to the
same results file.

- `run.py` — the runner and most scenarios; most of the other scenario scripts import it.
- `paths.py` — the scenarios of the relay path (instance 6), the entity path (7) and a
  stand-alone gateway (8).
- `restart.py` — B3, a clean Home Assistant restart, and B6, a killed container.
- `corrections.py` — the scenarios of the corrections of 2026-10-10 (G11): the comfort
  correction's limit and warning, the long-burn rule.
- `cutoff.py` — OC1 to OC6, the outdoor cut-off, and an outdoor sensor left out across a restart.
- `rooms.py` — a room's own devices: a thermometer that fails, a window that opens.
- `vt_boiler.py` — VT's central boiler deciding whether the boiler heats.
- `mixing.py` — MV1 to MV8, a circuit behind a mixing valve.
- `tank.py` — the hot-water request and the boiler's ignition counts, on a stand-alone instance.
- `upgrade.py` — Y1 and Y2, an upgrade from the stored data of two earlier betas.
- `upgrade_stores.py` — the stored data those upgrade scenarios start from, and their checks.
- `device_files.py` — X1, a broken device file put in place, and the plugin's refusal of it.
- `ems_esp_mqtt.py` — N11, EMS-ESP's boiler data heard on the bench's own MQTT broker.
- `sidebar.py` — P3, the setting "Boiler page in the sidebar" saved alone.
- `vt_dashboard.py` — DB1, the plugin in the real VTherm Dashboard.
- `vt_dashboard.mjs` — the browser step of DB1: it only looks, and the scenario judges.
- `page_checks.py` — what the Boiler page reads from the plugin (scenario P2), as pure checks.
- `history_copy.py` — the checks that the history copied at a start matches what was stored.
- `fahrenheit.py` — T1, what the plugin shows with Home Assistant in °F, as pure checks.
- `base.py` — walks an instance's options back to a base (`gateway`, `starts` or `mixing`).
- `options.py` — the options an instance is set up with, as data.
- `walk.py` — saves the options through Home Assistant's REST API item by item, as a user does.
- `setup_instance.py` — sets up a cleaned instance for a role (gateway, starts, relay, entity,
  stand-alone), or its MQTT entry.
- `vt_cycle.py` — switches every VT thermostat of an instance to a cycle of N minutes.
- `lib.py` — the small client for one instance; it connects to nothing else than the address
  `devenv/local.env` gives.

The scripts that hold only pure checks (`page_checks.py`, `history_copy.py`, `fahrenheit.py`,
`upgrade_stores.py`) are also run by in-process tests under `tests/`.
