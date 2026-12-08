# Plan — The boiler's data for AI assistants (MCP)

Status: built 2026-12-07 (M1–M3 ✅; M4 waits for the first stable release). Planned the same day at
the owner's request; the owner's decisions are below. One branch, one pull request to `dev`.
History once built: only the ✅ of a finished step is added.

**Release (the owner, 2026-12-08).** 0.2.3-beta.6 is `qas` 7a25dcf with the version, then `dev`'s newest work at the owner's word (#417 the lanes' bars, #418 CI, #419 the J4 report, #421 I21): I19, I20, I21, the plugin in the VTherm Dashboard and its look, the boiler's data for AI assistants, VT's "Stopped" ending heating at once, the tests on VT 12.0.0 and SmartPI 1.0.2, with J4 on 7a25dcf (the testing session's codes t to x) and the run on that `qas`.

## Where this comes from

Home Assistant serves "sets of AI tools" to AI assistants: to its own voice assistant when that
uses a language model, and to any client of its Model Context Protocol server (Settings → System →
AI). An integration can add tools to these sets. The plugin needs no MCP code of its own: it adds
tools, and Home Assistant serves them. The facts, read in Home Assistant 2026.10.4 and 2026.11.3:
`research/2026-12-07-mcp-llm-api.md`.

How others do it (2026-12-07): most of Home Assistant's own integrations (climate, light,
calendar, energy, history …) add their tools to the built-in sets through an `llm.py` platform —
to "Assist", which sees only the entities exposed to voice assistants, or to "Home Assistant"
(administrators). A few large ones register a set of their own (KNX, Matter, Z-Wave JS).
Versatile Thermostat adds its tools to "Assist" (`versatile_thermostat__list_vtherms`,
`get_status`, `diagnose`, `get_history`, `get_logs`, `get_plugins`), only for the thermostats
exposed to Assist. VT's author's own assistant (VTherm Assistant) accepts a fixed list of VT's tool
names, and its `get_plugins` knows a fixed list of plugins: this plugin appears there only once VT
changes.

## The owner's decisions (2026-12-07)

1. **As VT:** the tools go into "Assist", through an `llm.py` platform, and are offered only while
   at least one of the plugin's own entities is exposed to voice assistants. Home Assistant
   exposes temperature sensors by itself, so with its defaults the tools are on — as VT's are —
   until the user withdraws the plugin's entities in the "Expose" screen; the owner kept it so,
   the tools only reading (2026-12-07, after the build showed it). The rooms' tool covers only the
   rooms whose VT thermostat is exposed.
2. **Seven tools, all at once** (below).
3. **Read only:** no tool changes anything — not control, not a setting, not hot water.
4. **Privacy, said in the user guide:** what a tool returns goes to the AI provider the user chose.
5. **After the first stable release, not before:** a proposal to VT's author that his assistant
   accept the read-only tools of VT's plugins by a general rule, and that `get_plugins` read a
   diagnosis a plugin publishes through `vtherm_api` — so this plugin, and every other, appears
   there without a change on our side. With the entry in VT's add-on catalog
   (`plan-vtherm-dashboard.md`, decision 7). Each published only with the owner's consent.

## The tools

All named `vtherm_smart_boiler__…`, `integration` set, annotated read-only, idempotent, not
destructive, not open-world. Each answers from what the plugin already computes for its page and
the VTherm Dashboard — no new logic, zone data only through `vtherm_link.py`, no entity IDs by
name. Texts (alarm names, reasons, the journal's why) in Home Assistant's language, beside stable
codes; values in Home Assistant's units. While the plugin does not run: a clear error result, never
an exception.

| Tool | Answers |
|---|---|
| `boiler_status` | Whether the boiler heats now, the burner and its modulation, flow and return water, the curve's water now, outdoor temperature, pressure, hot water, the control's state |
| `alarms` | The alarms and warnings on now, with their reasons and since when, and the check points (the dashboard's `alarms` data) |
| `journal` | What the plugin noted and why, over a window the model asks for (default 24 h, at most 7 days), newest first, with a limit |
| `burner` | Starts per hour, median burn, short burns, burner hours, the verdict with its reasons |
| `heating_curve` | The curve's slope and shift, the water it gives now, the lowest and highest water, the suggested lowest water for mild days |
| `rooms` | Each exposed VT thermostat as the boiler sees it: calling now, its circuit, the room that lacks most, its shortfall, its window |
| `hot_water` | The tank's state, the last charges, a "heat now" run under way |

A short prompt fragment (English, for the model) says what the plugin is and that its tools only
read.

## Steps

| Step | What | Proof |
|---|---|---|
| **M1** ✅ | **The platform.** `llm.py` with `async_get_tools(hass, llm_context, api_id)`: `None` unless `api_id` is Assist's and one of the plugin's entities is exposed to the assistant in `llm_context` (as VT checks it); capability detection — nothing where Home Assistant lacks the `llm` platform | tools for Assist only; none for another set; none when nothing is exposed; Home Assistant's own platform gathering finds them |
| **M2** ✅ | **The seven tools**, their data shared with the commands that already build it (one builder each, used by both) | each tool's answer from a running entry; the plugin not running; the rooms' exposure; the journal's window and limit; every name prefixed and every tool read-only |
| **M3** ✅ | **Docs**: the user guide (EN, PL) — how to turn the tools on, what they answer, that they only read, privacy; the technical docs (EN, PL); the changelog under `[Unreleased]` | — |
| M4 | *After the first stable release*: decision 5 | — |

## Order

M1, M2, M3 on one branch; the full checks, with each new module's coverage measured (P-35: at
least 95 %), before each commit; one pull request to `dev`. Its "J4 impact": no J4 scenario has an
AI assistant; a check by hand on the test Home Assistant needs its MCP server set up and the
plugin's entities exposed.
