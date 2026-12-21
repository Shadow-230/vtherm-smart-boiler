# Plan — A bench for the plugin's control

Status: planned on 2026-12-10 at the owner's request ("save it as a plan to build, probably as a
separate repository"), after reading KipK's `vtherm_bench`. Where it stands:
[the board](../plan.md). B0 holds the owner's decisions and the new repository. It holds nothing up:
no other step of the plugin waits for the bench. History once built: only the ✅ of a finished step
is added.

## Start here

1. Read this plan whole. Then read `sim/simulator.py`, `sim/custom_components/boiler_sim/plant.py`
   and `profiles.py`, and `tests/sim/test_control_loop.py` (`LoopController`, the starts criterion,
   comfort parity). The bench is built from them.
2. Nothing starts before B0: the owner's answers to the decisions below, and the repository the
   owner creates.
3. Simulator work may go ahead beside 0.3 (`plan-0.3.md`, "Releases after 0.2.5"). The bench is
   that kind of work.

## Where this comes from

**`vtherm_bench`** (https://github.com/KipK/vtherm_bench; read over the network on 2026-12-10,
notes in `research/2026-12-10-vtherm-bench.md`). It is a closed-loop simulation bench for VT's
proportional algorithms of one thermostat: SmartPI, and VT's TPI with auto-TPI. It was created on
2026-12-05, says "under construction", and is Apache-2.0. It runs the real algorithm, made by its
`vtherm_api` factory, with a copy of VT's thermostat runtime and stand-ins for Home Assistant. It
compares versions of an algorithm ("arms") over room types ("cells") and sensor noise ("seeds").
It freezes every input of a set of runs. It judges by rules declared before the runs: an arm is
"no worse" than the reference arm within `max(absolute, 2 × noise floor)`, the noise floor being
the spread of the reference arm over the seeds. It writes a static HTML report. It also has a
simple boiler: the water's temperature, burner pauses, VT's central-boiler threshold.

Why the plugin cannot use it as it is:

- It drives one thermostat's algorithm. The plugin is a feature manager and a boiler controller
  for the whole house, over many zones. Its boiler only runs or pauses; it takes no flow setpoint,
  does not modulate, has no OpenTherm and no hot water.
- No code is taken from another application, whatever its licence (`CLAUDE.md`). Its method is an
  idea we may use.
- Running it needs local clones of VT, SmartPI and `vtherm_api` and an install in the home
  directory: against this project's rules without the owner's consent.
- It is a few days old and its interfaces will change.

What this repository already has:

- A physics simulator (`sim/`): a modulating or on/off boiler with its hysteresis, restart lockout
  and pump overrun, hot water, faults, gateway and EMS-ESP overrides, a water loop, many zones with
  EN 442 emitters and their inertia, houses, weather, mixing circuits.
- Whole scenarios (`sim/simulator.py`) with a controller called every control period.
- The plugin's control step wired to it as the integration wires it (`LoopController` in
  `tests/sim/test_control_loop.py`), with J4's starts criterion and comfort parity.

What is missing is one question asked the same way every time: **is this change of control no
worse than the one before — starts, comfort, energy, safety — on many boilers and houses, not only
on J4's and the owner's?** Today each test checks a few scenarios, pass or fail. The restart pause
was tried on the simulator once, by hand (I13.6). Plan 0.3's part A (the heat call and
anti-cycling, W1–W8) and W12 are to be "designed in the simulator first".

## What the bench is

| Term | Meaning |
|---|---|
| Arm | One version of the plugin's control: a commit of this repository, with options as the user stores them. One special arm, "boiler alone", runs the boiler on its own regulation, without the plugin |
| Cell | One case: a boiler, a house, its zones and how they are driven, the weather, hot water, timed events (a lost link, a gateway reset, a setpoint change) |
| Seed | One variation of a cell: sensor rounding and noise, weather jitter, hot-water draw times, the zones' cycle phases |
| Lot | Every arm × cell × seed of one bench file |
| Freeze | The hash of everything a lot depends on. Changed inputs make a new lot, never mixed results |
| Verdict | The lot judged by the rules of the bench file, written before the lot runs |

## Proposed decisions (the owner's answers at B0)

1. **A repository of its own** (the owner, 2026-12-10: "probably"). Proposed name
   `smart-boiler-bench`, public, Apache-2.0, on the owner's account. The owner creates it and adds
   the bot as a collaborator; Claude creates no repository. Its flow: a working branch, then a pull
   request to `main` — no `dev`, `qas` or releases, as nothing is installed from it. Its folder on
   this machine, next to this project (`/home/ai/projects/smart-boiler-bench/`), is outside this
   project's directory: the owner's consent. Why apart: lots run for hours of CPU and do not belong
   in the plugin's CI; their results are large; the plugin's repository stays the product. The
   cost: two repositories to keep in step, held small by decision 3.
2. **Ideas only from `vtherm_bench`**: arms, cells, seeds, freeze, rules declared first, the noise
   floor, the report. No code. Its README names it as the source of the method.
3. **A small contract in this repository.** The closed loop moves out of
   `tests/sim/test_control_loop.py` into `sim/` (name chosen at B1), with a contract version.
   Tests and the bench use the same wiring. A commit older than the contract cannot be an arm: the
   first reference is the commit that adds it.
4. **Each arm runs on its own commit, the simulator included.** The simulator imports the core
   (`History`, `EmitterType`), so an arm cannot take its control from one commit and the plant from
   another. The bench hashes the simulation's files (`sim/`) of every arm and refuses a lot whose
   arms differ there, unless the bench file says the simulator is what is compared. An arm's code
   comes from a `git worktree` of this repository's local checkout at that commit, in the bench's
   cache: our own repository, nothing fetched from elsewhere. One worker process per arm, so two
   commits' modules never meet.
5. **The judge is not the judged.** The bench computes its values with its own code, from the
   plant's recorded truth, saved by each run in a neutral form (plain arrays). It never uses the
   arm's own monitor: a change to the monitor must not change its own verdict. Thresholds (a short
   burn, a condensing return) are the bench file's, each with its source, the same ones the
   plugin's monitor uses.
6. **"Boiler alone" is an arm in every lot.** It is the boiler's own regulation (a scenario without
   a controller), the reference J4's criteria already use.
7. **Runs on this machine, not on GitHub.** The bench repository's CI runs only its own tests and a
   short smoke lot.
8. **The report without new packages.** A Markdown verdict and one static HTML page with charts
   drawn as SVG by Python's standard library. Any package (a chart library, numpy) only with the
   owner's consent. The bench repository's environment is set up like this one (`.tools/`,
   `.venv/`, `scripts/env.sh`); its packages (Python 3.14, PyYAML, pytest, ruff, mypy) listed for
   consent at B0.
9. **Values with their source.** Cells use generic profiles, each value with a published source or
   marked test-only, as `profiles.py` does now. Never the author's house: `home-assessment.md` is
   never a source.
10. **Offline.** The bench connects to nothing: no Home Assistant, no network while it runs.
11. **Its place in the plugin's work, later.** Once the first benches show it is worth it, a pull
    request that changes control (`core/` control, the curve, the guards, the loop) could carry a
    section "Bench" — the verdict and the lot's freeze — beside "J4 impact". That rule enters
    `CLAUDE.md` only on the owner's word.

## What it measures

**Hard checks, every run, no tolerance.** A failed one makes the lot red whatever the comparison:

- no setpoint outside the hard limits;
- nothing written while the link is lost;
- a hand-back returns the boiler to its own control;
- heating is never held off while zones call;
- no exception in the arm.

**Values compared with the reference arm**, per cell, the mean over the seeds:

| Area | Values |
|---|---|
| Burner | Starts per hour, short burns, median burn, burner hours, CH switchings |
| Comfort | Per room: mean shortfall below its setpoint, degree-hours below the setpoint's band, the worst room, overshoot above the band, time to reach a raised setpoint |
| Water | Flow and return, the share of time the return is low enough to condense |
| Energy | Heating kWh (`SimResult.ch_kwh`), per degree-day |
| Writes | Setpoint and CH writes, time under override, hand-backs |

Rules: "no worse" than the reference within `max(absolute, 2 × noise floor)`; "gain" where a change
aims at something (fewer starts with the same comfort). The tests' starts criterion and comfort
parity (`tests/sim/test_control_loop.py`) become rules too, so the bench and the tests can be seen
to agree.

## Cells

From the simulator's profiles, widened where a source allows:

- boilers: `BOILERS` (condensing small and large, non-condensing, short-cycling);
- houses: `HOUSES` (average, well insulated, leaky);
- zone layouts: radiators, underfloor, the light bedroom, the shared loop, a mixing circuit (I28);
- how zones are driven: thermostatic heads, VT's TPI with its cycle, SmartPI's learning;
- weather: daily means from deep frost to mild, with and without a daily swing;
- hot water: none, typical draws, a charge during heating;
- timed events: a lost link, a gateway reset, a setpoint raised or lowered, VT's "Stopped".

Today the simulator gives the same result every time. B1 adds the seeded variation, off by
default, so today's tests stay as they are.

## Steps

| Step | Where | What | Proof |
|---|---|---|---|
| **B0** 🔒 | — | The owner's answers to the decisions above; the repository created by the owner, the bot added; its folder on this machine; its packages | — |
| **B1** | this repository | The contract: the closed loop moved into `sim/`, its version, the tests on it. A seeded variation in `Scenario`, off by default. A run's record in a neutral form | the control-loop tests give the same results as before; one seed gives the same run twice, bit for bit; two seeds differ |
| **B2** | bench | The bench file (YAML) and its check; arms from commits through `git worktree`; one worker per arm; the simulation-files check; one run to a record. The bench repository's `CLAUDE.md`, from this one's rules | a bench file with a wrong cell, option or commit refused with a clear message; two arms with different simulators refused; one run recorded |
| **B3** | bench | The values, the hard checks, the rules, the verdict (`eval.md`, `eval.json`) | each value against a hand-made record; each hard check failed on purpose; a rule judged against a known spread |
| **B4** | bench | The lot: a process pool, resume after a stop, the freeze, results in the cache (git-ignored), a stop on low memory | a stopped lot resumes; a changed input makes a new lot; a lot already run is not run again |
| **B5** | bench | The report: the verdict, each value's spread per arm, each run's charts with the arms overlaid; it follows a running lot | the page from a small lot, checked at 1280 and 390 px |
| **B6** | bench | The first bench: `dev` of the day against "boiler alone" over the whole catalog; the noise floor measured; what it shows reported to the owner, nothing changed in the plugin because of it | the verdict and the report |
| **B7** | both | Docs: the bench's README (how to write a bench file, run a lot, read a verdict); this repository's development plan and `CLAUDE.md` point to it; decision 11 if the owner agrees | — |

## Later (not planned)

- **Real VT and SmartPI in the loop** instead of the stand-ins: VT's TPI and SmartPI from `vendor/`
  (VT 12.0.0, SmartPI 1.0.2), driven through `vtherm_api` as VT drives them, as `vtherm_bench`
  does for one room. Large; only if the stand-ins prove too rough.
- **A proposal to `vtherm_bench`'s author**: a boiler that takes a flow setpoint, so that SmartPI is
  checked against a boiler under a controller like ours. Published only with the owner's consent,
  after the first stable release.

## What the bench is not

It replaces no test: the unit tests, the real-VT tests and J4 stay. A simulated house is not a
real one: a verdict compares two versions, it does not prove comfort in a home. The owner still
reviews before anything reaches a real boiler (`plan-0.2.md`, K4).

## J4

None: the bench runs offline. J4 stays the acceptance in a real Home Assistant.
