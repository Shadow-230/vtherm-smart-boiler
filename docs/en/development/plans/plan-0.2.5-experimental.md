# Plan 0.2.5, item 3 — "Experimental" removed

Status: planned 2026-12-16, not started. Built only at the owner's word, through the flow of
`CLAUDE.md` ("Building a step with subagents"), on its own branch with one pull request to `dev`.
One decision waits for the owner (E-D1 🔒); it holds up only the README's and the guide's boxes
(X.4), not the rest. Revised the same day after an independent critique (the README's overview
pictures, all four settings fixtures, the changelog's **Diagnostics** item). History once built:
only the ✅ of a finished step is added.

**Approved by the owner on 2026-12-16:** E-D1 (a). The page's tests and the e2e fixtures go to
`sb-test-writer` (the guard, the owner, 2026-12-16).

## Where this comes from

[`plan-0.2.5.md`](plan-0.2.5.md), item 3, from the owner's decision of 2026-12-15: "experimental"
goes from the plugin's texts and documents. Raw notes: `research/2026-12-16-0.2.5-small-plans-findings.md`.

## The owner's decisions (2026-12-15)

1. "Experimental" goes from the plugin's texts and documents.
2. Control works as today: off until the user switches it on; "Monitoring only" stays. Removing
   the monitoring mode itself is for later (`plan-0.3.md`, "Releases after 0.2.5").
3. The entity's new name changes its entity id only on new installations; an existing one keeps
   its id, so users' automations keep working. The release note says so.

No value or rule of control is set: no source in the literature is needed (the literature check of
2026-12-15, item 3: "a word, no fact").

## Facts

Verified on `dev` 57a9af3e and, for Home Assistant, in its 2026.11.3 code in `.venv`.

### Where the word stands

| Place | Now | Becomes |
|---|---|---|
| `custom_components/vtherm_smart_boiler/binary_sensor.py:127` | the control entity's attribute `"experimental": True` | removed |
| `translations/en.json:234` / `pl.json:234` (`config.step.menu.menu_options.control`) | "Control device (experimental)" / "Urządzenie sterujące (eksperymentalne)" | "Control device" / "Urządzenie sterujące" |
| `:298` (`config.step.control.title`) | "Control (experimental)" / "Sterowanie (eksperymentalne)" | "Control" / "Sterowanie" |
| `:542` (`options.step.init.menu_options.control`) | as `:234` | as `:234` |
| `:575` (`options.step.mode.data_description.control_on`) | "On: the plugin controls the boiler (experimental); off: …" / "Włączone: wtyczka steruje kotłem (eksperymentalne); wyłączone: …" | the same without "(experimental)" / "(eksperymentalne)" |
| `:819` (`options.step.control.title`) | as `:298` | as `:298` |
| `:2418` (`entity.binary_sensor.control.name`) | "Control (experimental)" / "Sterowanie (eksperymentalne)" | "Control" / "Sterowanie" |
| `:2567-2569` (`entity.binary_sensor.control.state_attributes.experimental`) | "Experimental" / "Eksperymentalne" | removed with the attribute |
| `custom_components/vtherm_smart_boiler/frontend/translations/en.json:26` / `pl.json:26` (`control.experimental`) | "(experimental)" / "(eksperymentalne)" | removed |
| `frontend/src/overview.ts:386` | "Control" followed by the muted "(experimental)" | "Control" alone |
| `custom_components/vtherm_smart_boiler/frontend/vtherm-smart-boiler-panel.js` | the bundle carries the frontend's text | rebuilt |
| `frontend/e2e/fixtures/settings-en-simple.json:1115,1121,1175`, `settings-en-advanced.json:1868,1874,1928`, `settings-pl-simple.json:1115,1121,1175`, `settings-pl-advanced.json:1868,1874,1928` (three lines each: the menu's label, the step's title, the description of "Control on") | the settings' answers as the plugin gives them, kept by `tests/integration/test_e2e_fixtures.py` | all four regenerated (`UPDATE_E2E_FIXTURES=1`) |
| `docs/images/overview-en.png` (`README.md:95`), `overview-pl.png` (`README.pl.md:100`) | real screenshots (298797b6, 2026-12-12) whose control row reads "Control (experimental)" | retaken in the owner-started session of W30's D3 ([`plan-0.2.5-w30.md`](plan-0.2.5-w30.md), W30.5), after W31 (X.5); until then this pull request's description says the pictures follow |
| `tests/test_translations.py:1210-1213` | the control entity's name "Control (experimental)" / "Sterowanie (eksperymentalne)" | "Control" / "Sterowanie" |
| `README.md:21-24`, `README.pl.md:21-24` | the box "Control is experimental." | as E-D1 says |
| `docs/en/user-guide/user-guide.md:7-8` / `docs/pl/user-guide/user-guide.md:7-8` | the same box | as E-D1 says |
| guide EN `:246, 455, 460, 469, 1838, 2323, 2517, 3034`; PL `:263, 481, 486, 496, 1911, 2071, 2421, 2618, 3151` | **Control (experimental)** / **Sterowanie (eksperymentalne)**, the entity's name (PL `:2071` names it where EN `:1990` quotes only the message) | **Control** / **Sterowanie** |
| `docs/en/specification/scope.md:1468` / `docs/pl/specification/scope.md:1556` | "control is experimental and opt-in" / "sterowanie jest eksperymentalne i dobrowolne" | "control is opt-in" / "sterowanie jest dobrowolne" |

Left as they are (history, or the word in another sense): the released sections of `CHANGELOG.md`;
the plans and reviews; `docs/en/testing/reports/0.2.3.md:1076`; `docs/en/development/plan.md:95`
and its Polish twin, which describe 0.2 as it was released ("opt-in, marked experimental");
`tests/integration/test_control.py:3982` and `:6410`, the id of the old *switch* that I11 removed
(a stale registry entry the test makes on purpose). `grep -rni experimental` over
`custom_components/`, `frontend/src/`, `sim/`, `tools/`, `devenv/` and `tests/` finds nothing
else; nothing in `devenv/j4/*.py` names the word or the entity's name.

### What reads the attribute and the name

- **The attribute `experimental`:** nothing. No code in `custom_components/` (diagnostics,
  `llm.py`, the dashboard module, the websocket views), `frontend/src/`, `frontend/e2e/`, `tests/`,
  `devenv/` or `sim/` reads it. `llm.py` does not pass the control entity's attributes on.
- **The test that every attribute written has a translated name** (TB-36,
  `tests/integration/test_features.py:700-725`) and **the test that every text is used**
  (P-76, `tests/test_translations.py:1048-1053`, `_unused_keys` at `:993-1036`): once the
  attribute goes, its text `state_attributes.experimental` must go too, or P-76 fails —
  unless the literal `"experimental"` is still in the code, which it will not be.
- **The frontend's texts** have a parity and a no-empty test (`frontend/src/localize.test.ts:63-77`)
  and no unused-key test: `control.experimental` is removed by hand with its one use.
- **How the page, the dashboard and J4 find the entity:** by its unique id `{entry_id}_control`
  through the registry, in the installation view (`tests/integration/test_control.py:3976-3990`:
  `view["entities"]["control"]`; `devenv/j4/base.py:57`). The name plays no part.

### The entity id after the new name

- `homeassistant/helpers/entity_registry.py:1648-1665` (2026.11.3): `async_get_or_create` finds an
  entry by its domain, platform and unique id and calls `_async_update_entity` without
  `new_entity_id`; the id changes only with `new_entity_id` (`:2134-2144`). The entry's
  `original_name` is updated. So **an existing installation keeps its id** (for example
  `binary_sensor.boiler_control_experimental`) and shows the new name, unless the user gave the
  entity a name of their own, which stays.
- `homeassistant/helpers/entity_platform.py:228-262` with `generated/languages.py:75`: a new
  entity's id comes from its name in Home Assistant's language where that language is in
  `NATIVE_ENTITY_IDS` (English and Polish among them), otherwise from the English name; the
  device's name comes first. So **a new installation** gets an id from "Control" /
  "Sterowanie" after the device's name (e.g. `binary_sensor.boiler_control` with the default
  device name in English). No other entity of the plugin is named "Control" alone (the alarms are
  "Control: …"), so no id clashes.
- Assumed, not checked here: Home Assistant's entity settings let a user change an entity's id by
  hand. The release note does not rely on it.

## For the owner

- **E-D1 🔒 The box at the top of the README and the user guide.** Its title says "Control is
  experimental"; its text says how control was tested, that it stays off until switched on, to
  switch it on where the heating can be watched at first, and to report what is seen.
  (a) *Recommended:* the box stays, under a title without the word — "**Control is off until you
  switch it on.**" / "**Sterowanie jest wyłączone, dopóki go nie włączysz.**" — and its text keeps
  the test status, the advice to watch the heating at first, and the link to report; only
  "experimental" goes. The advice is the cautious part (`CLAUDE.md`: a bug means a cold house).
  (b) The box goes; the introduction keeps one sentence: control is off until you switch it on.

## Steps

| Step | What | Who | Proof |
|---|---|---|---|
| **X.1** ✅ | `binary_sensor.py`: the attribute `experimental` removed. The backend's texts (`translations/en.json`, `pl.json`) as the table says, word for word, the attribute's text removed in both. The frontend's texts: `control.experimental` removed from `frontend/translations/en.json` and `pl.json`; `frontend/src/overview.ts:386` shows `control.label` alone (the `muted` span goes). No other change | `sb-coder` | `npm run check`; the tests of X.2 |
| **X.2** ✅ | The tests below. The Python tests in `tests/` (the test writer's role); the one vitest test in `frontend/src/` by a separate agent with the coder's role (the test writer's guard allows only `tests/` and matches paths by prefix, so `frontend/src/*.test.ts` cannot be allowed alone), given this plan only; the owner may instead widen the tests role's guard to the vitest files, until then this fallback holds | `sb-test-writer`; a second `sb-coder` for the vitest test | the tests pass |
| **X.3** ✅ | The main session: merges; regenerates `frontend/e2e/fixtures/` (`UPDATE_E2E_FIXTURES=1 scripts/env.sh python -m pytest -q tests/integration/test_e2e_fixtures.py`; no subagent role writes there) and checks that the diff touches exactly the four settings fixtures — `settings-en-simple.json`, `settings-en-advanced.json`, `settings-pl-simple.json`, `settings-pl-advanced.json` — three lines each, and only drops the word ("(experimental)" / "(eksperymentalne)"), nothing else in them or in the other fixtures; builds the bundle where `frontend/node_modules` is a real folder and commits it; runs the full checks of `CLAUDE.md`, `npm test` and `npm run e2e` | main session | CI's bundle check; the fixture test |
| **X.4** ✅ | Docs, EN and PL (below); the boxes as E-D1 says; the changelog's two items, **Changed** and **Diagnostics** (the removed attribute `experimental`) | `sb-docs-writer` | `sb-docs-critic` |
| **X.5** 🔒 | `docs/images/overview-en.png`, `overview-pl.png` retaken: in the test session the owner starts for W30's pictures ([`plan-0.2.5-w30.md`](plan-0.2.5-w30.md), W30.5, its D3), once this change and item 1 (W31, which changes the page's texts) are deployed there; the same view and size as 298797b6's (the Overview tab, 1280 × 1000); the other pictures in `docs/images/` looked at in the same session for the word. A pull request of its own, before the release; this item's pull request says the pictures follow | main session, in the owner's session | the owner looks at them |

X.1 and X.2 run side by side; X.3 after both; X.4 beside X.3 (only its boxes wait for E-D1); X.5 in
the owner's session, after W31.

## The tests

Nothing here reaches control or the boiler: the outcome asserted is what the user sees and what
the entity carries. Each place the changed data enters or leaves is tested both ways.

- **The texts** (`tests/test_translations.py`): the control entity's name is "Control" /
  "Sterowanie" (the test at `:1198-1213` updated); negative — no text in the backend's
  `translations/*.json` or the frontend's `frontend/translations/*.json`, any language, contains
  "experimental", "eksperyment" (case-insensitive): a new test over every value of every file.
  The parity (both directions) and P-76's every-key-used stay green with the attribute's text gone.
- **The settings' texts** (the options flow, as `test_config_flow.py` reads its steps): the
  control step's title, the menu's "Control device" and the description of "Control on" in English
  and Polish, word for word, without the word.
- **The entity's attributes** (`tests/integration/`, the control rig): with control off, on,
  blocked, and on the relay path, `experimental` is not among the attributes; every other attribute
  is as before (`blockers`, `blockers_text`, `blocked_by`, `blocked_by_text`, `hand_back_effect`,
  `frost_protection_by`, `off_by`, `allowed_services`; `confirmation` on the relay path;
  `outage_effect` stand-alone) — the change takes away one key, nothing else; the entity's state
  (on/off) follows the wish exactly as before, and nothing is written to the boiler by the change
  (the rig's recorded calls with control off are empty, as before).
- **The entity id kept** (`tests/integration/`): a registry entry made before the set-up —
  domain `binary_sensor`, the plugin's platform, unique id `{entry_id}_control`, object id
  `boiler_control_experimental` — keeps that id after the set-up, its state is written there, its
  name is the new one, and the installation view names that id; negative — no second control
  entity is created (exactly one `binary_sensor` with that unique id), and an entry the user
  renamed keeps the user's name. **A new installation** (no entry before) gets
  `binary_sensor.boiler_control` with the default device name in English.
- **The page** (vitest, the Overview): the control row reads "Control" in English and "Sterowanie"
  in Polish, with no muted span and no "(experimental)" / "(eksperymentalne)"; the On/Off pill
  unchanged; negative — the key `control.experimental` is in neither language file.
- **The fixtures** (`tests/integration/test_e2e_fixtures.py`): green after X.3's regeneration; no
  file under `frontend/e2e/fixtures/` contains "experimental" or "eksperyment" (case-insensitive),
  the four settings fixtures named in X.3 included.

## J4

None. No scenario in `devenv/j4/*.py` reads the control entity's name, its id by name, or the
attribute: J4 finds the entity through the installation view by its unique id
(`devenv/j4/base.py:57`). What covers the change: the tests above, the fixture test, and the
browser tests T2 and T3 on the regenerated fixtures (X.3).

## Docs to change

- `README.md`, `README.pl.md` (l. 21-24) and the user guide's box (EN, PL l. 7-8): as E-D1 says.
- The user guide, EN (l. 246, 455, 460, 469, 1838, 2323, 2517, 3034) and PL (l. 263, 481, 486,
  496, 1911, 2071, 2421, 2618, 3151): **Control** / **Sterowanie** for the entity. Where the guide
  tells how to find the entity, one sentence (EN l. 246 and its twin): on installations made
  before this version the entity keeps its old id (e.g. `binary_sensor.boiler_control_experimental`),
  under the new name.
- `docs/en/specification/scope.md:1468`, `docs/pl/specification/scope.md:1556`: "control is
  opt-in" / "sterowanie jest dobrowolne" (the rest of the row stays).
- `CHANGELOG.md`, `[Unreleased]`, in the owner's format ("Topic: what it does now … Before, …",
  no pull request numbers or step codes, attributes in backticks), two items:
  - **Changed**: "Control's name: the entity **Control** (Polish **Sterowanie**) and the settings
    no longer say "experimental". Control still stays off until an administrator switches it on,
    and "Monitoring only" stays. An existing installation keeps the entity's id, so automations
    keep working; a new one gets an id from the new name. Before, the entity was **Control
    (experimental)**."
  - **Diagnostics**: "Control: the attribute `experimental` is gone. Before, it was always
    `true`."
- `docs/images/overview-en.png`, `overview-pl.png`: not in this pull request (X.5); its
  description says the pictures follow.
- `docs/en/development/plan.md`, `docs/pl/development/plan.md`: this step plan listed beside
  `plan-0.2.5.md`.
- The release's own notes (item 10 of `plan-0.2.5.md`) carry the entity's new name and the id
  kept; written at the release's preparation, not here.

## Out of scope

- Any change in behaviour: control off by default, the opt-in, "Monitoring only", the control
  modes.
- Removing the monitoring mode (`plan-0.3.md`, "Releases after 0.2.5").
- Changing an existing installation's entity id (no migration renames it).
- The README's overview pictures within this pull request (X.5, in the owner's session).
- The history: released changelog sections, plans, reviews, dated reports, the development plan's
  row for 0.2.
