[Polska wersja](../../pl/specification/scope.md)

# Smart Boiler for Versatile Thermostat — Scope

Status: current.

General scope of the plugin, valid for any installation. Working rules and verified facts:
`CLAUDE.md`. Development plan: `docs/en/development/plan.md`. "Decision n" and "answer X" refer to the user's
decisions of 2026-09-26/27 and answers of 2026-09-27 in `docs/en/development/plans/plan-0.2.2.md`; S-n and P-n to the
problems of `docs/en/development/reviews/review-2026-09-26.md`. "(provisional)" marks a value or rule that is the plugin's own choice: it is not
taken from a published source or from the boiler's own data, and it is checked again on
real boilers' data.

## 1. What it is

A **native Versatile Thermostat (VT) plugin that optimises how a central heating boiler runs**
— gas, oil, electric or another fuel, any boiler Home Assistant can talk to (§5 "Boilers"; heat
pumps excluded): fewer and longer burns, more condensing where the boiler condenses, less fuel per
degree-day — while room comfort stays the same and the zone algorithms' room models are not
damaged. What the plugin can do depends on what the boiler's link can write (§5): the water
temperature, or only on and off; the condensing and gas figures need a condensing gas boiler
and the signals for them.

Its edge over the boiler alone: it knows from VT what the rooms actually need.

**What it is not:** a room controller (rooms belong to VT and its zone algorithms), valve control
(one narrow exception, off by default: §9),
a heat pump controller (excluded), or anything that sends data outside. An AI assistant the user
sets up in Home Assistant can read the plugin's data through its read-only tools (§7, "Across all
stages"), and sends what it reads to the AI provider the user chose.

## 2. Why a plugin

- VT's central boiler feature is on/off only.
- The VT author declined boiler water control (issues #660, #451) and directs new features to
  plugins (#2010).
- No boiler or OpenTherm plugin exists in the VT ecosystem (checked 2026-09-24).
  `vtherm_pellet_stove` (2026-09-22) drives a central pellet stove — a reference for how a
  plugin controls a heat source.

## 3. Principles

1. **Native** — HACS install and config flow; the user needs no automations, scripts, blueprints,
   helpers or YAML (the test HA may use them).
2. **Universal** — boilers, circuits, zones and zone algorithms described by profiles, wizard
   answers and detected capabilities, never by constants. A missing capability switches the
   feature off with a visible reason. Entities that expose the plugin's data are created by the
   plugin; entities it needs — inputs and write targets — are picked by the user in the config
   flow. Most installations give only some of the inputs: every feature works with what it has,
   and missing data never switches heating off by itself (the missing-data rule, §7). The stated
   exceptions are in principle 12. One of them has no time limit and is the user's own choice, off
   by default: with the limit of open valves on, a valve that cannot be read counts as shut, and
   that can lock heating off for as long as it lasts (principle 12, exception 8).
3. **Central water, local valves** — each circuit has one water temperature and its own curve;
   the plugin decides it centrally (flow-setpoint mode), leaves it to the boiler's own regulation
   (the thermostat-like mode, later), or supplies a circuit that has its own controller; a
   circuit behind a mixing valve gets its own water, and the plugin runs its valve (I28). Zones throttle with
   their valves; information flows from the boiler to the zones. A boiler switched on and off
   by a relay (class 3) gets only heating on and off: its water temperature stays the boiler's.
4. **Do not damage other models** — tell zone algorithms when the boiler gives no heat (one
   "gives no heat" sensor the user picks in SmartPI 1.0 or uses in an automation); never pause or
   change their learning (I12.9, the user's decision of 2026-11-25). A VT that asks plugins about
   its boiler (from version 14) is told too while the plugin holds heating back, so its Auto-TPI
   does not learn from cycles with no heat (W61, §7).
5. **Safe** — the fixed safeguards of principle 11 always apply; the limits are set by the user,
   with cautious defaults.
6. **Local** — nothing is sent outside.
7. **English with HA translations** — nothing user-facing hard-coded.
8. **Suggest by default** — automatic changes only within the tuning band.
9. **Weather counted once** — the heating curve is the weather channel; zone signals only
   correct it. A zone algorithm with an outdoor term of its own (TPI's `tpi_coef_ext`, SmartPI's
   `u_ff1`) counts weather a second time; the documentation says how to set it alongside the
   plugin. TPI's term is a setting; SmartPI 0.4.0 learns its own outdoor term (`u_ff1`), which
   cannot be set, and the documentation says so (S-50).
10. **Two kinds of users** — a regular user gets working defaults, few questions and plain
    findings; a power user gets every parameter, diagnostics and overrides. The level changes
    what is visible, never how the plugin behaves. When switching from advanced to simple, the
    user chooses whether to restore advanced settings to their defaults or keep them hidden;
    kept settings stay active, and the simple view shows that some advanced settings differ
    from defaults.
11. **The user decides, informed** — control choices belong to the user: write path, hand-back
    method, control mode (flow setpoint, on/off, and later thermostat-like), limits, curve,
    the flue-gas limits; when to heat is VT's (principle 12), except above an outdoor
    temperature: the outdoor cut-off (W33) is the user's choice too, **on by default** at 20 °C
    with a band of 1 K — an option that ships on, with a one-time notice after an update,
    because a warm-weather shutoff is what makers' controllers do from the factory. The other is the
    switch "Ignore the limits below 7 °C" of each room (W67; the switch for each room is the owner's decision, that it is on at first was told to him), **on for every room at first**: it
    works only where the limit of open valves is chosen, and it only lets through a call that VT or
    Zone Boiler Demand already makes. The limit of
    open valves (W61), the least pause after heating (W4) and the last valves held open for the pump
    (W9) are the user's choice as well, **off by default** (principle 12, exceptions 8 to 10).
    Each has a cautious default and a description of what it does and what it risks — in the config flow and
    in the documentation. Fixed safeguards, not
    options, for every write (flow setpoint, CH on/off, the thermostat-like
    mode's values to the boiler, a relay): no write without fresh input data — water-temperature control needs flame
    and flow known, and a relay's link is the relay itself; values within hard limits, except
    "off" and the hand-back value, which have checks of their own (§7) — the hand-back value
    still within the circuit maximum and the highest water temperature (S-21); nothing written
    to the boiler's persistent memory — control writes only to targets whose values expire or
    that the device holds (§7); nothing written to hot water — "heat hot water now" only asks
    the user's automation (I22), and the one write left is the first start's return, once, of a
    setpoint the removed built-in "heat now" left raised (§7); a write-rate guard
    against a runaway loop (a repeated write waits
    at most one control step); read-back of every write, or the value marked unconfirmed when
    nothing independent of the plugin reports it — a relay's own reported state confirms the
    relay, though not that the boiler heats; a value changed from outside judged by four classes
    — a lost command is sent again, a value ignored from the start is no longer sent, a clip is
    accepted, and another controller is rewritten once, then the plugin steps aside with a full
    safe hand-back — never a fight (§7); hand-back on every exit in a safe order (one exception: a
    settings save while control heats through a setpoint that lapses by itself, §7), with every
    override cleared, never held back by a guard, and retried until it is confirmed — except a
    target another controller takes after the hand-back, which counts as handed back, and a
    mixing valve's hand-back that failed while the plugin no longer drives the valve, which is
    told by one notice and not retried (§7); control
    only with a known hand-back and, for setpoint control, a source for the confirmed setpoint;
    on a failed outdoor sensor a safe fallback setpoint, never zero heat, or in the thermostat-like
    mode its values cleared so the boiler's own control carries on; the DHW-enable bit kept as it
    was. The values of limits are options; the guards themselves are not, and none of them
    decides whether to heat (principle 12). The limit of open valves and the least pause do hold
    heating off; they are options the user switches on, not guards of this kind. A relay that reports no state of its own is
    controlled with blind repeats and shown as "controlled without confirmation"; freshness then
    applies to the inputs of the decision — the zones and the outdoor temperature.
12. **VT decides whether to heat** — VT's central boiler, with its own thresholds and activation
    delay, switches a helper the plugin follows (I12): heating goes on and off as VT decides —
    on at once, off once VT's "off" has lasted the hold, as VT drops for a moment at its
    cycles' boundaries (I12.23, I17.1; its length from the installation's data, I26.2) — and
    where the plugin heats as VT starts to wait its activation delay, once that wait is over
    (I23: the delay lets slow valves open before the boiler starts; while it heats, waiting gains
    nothing); both holds only while the burner burns where the flame is known (I26.1), and hot
    water running ends or prevents both, the flame known or not; where it
    is not known — no flame signal picked, the signal unavailable, or stale past its age limit —
    both run by time: the hold of VT's "off" for the hold in force (120 s by default), and the
    hold through VT's activation delay for VT's delay + 30 s, at most 630 s (VT's form takes
    0–600 s). Only the relay path goes on with the flame not known (on the water path no write
    follows), so there a boiler that had stopped on its own thermostat may light again within a
    hold; the plugin
    decides only how warm the water is — the curve, the limits and the ramp. Beyond these holds and the exceptions
    stated below, nothing the plugin
    counts or times holds heating off, or on, against VT: an old boiler with a high minimum output cycles a lot
    on its own, and blocking it would leave the house cold. Frequent starts are information — an
    alarm with its threshold, and the diagnosis. (The user's decision, 2026-09-25.) The stated
    exceptions, each with its reason (§7; the user's decisions of 2026-09-26/27, the sixth of
    2026-12-18, the eighth to the tenth of 2027-01-01):
    1. The recognition period, at most 10 min after Home Assistant starts or VT reloads: no new
       decision, the last command kept. Reason: the zones report one by one. Two things still turn a
       kept "heat" off: the boiler's own fault (exception 4) and, where it is switched on, the limit
       of open valves (exception 8).
    2. The grace period: a zone that becomes unknown keeps its last answer for 10 min. Reason:
       reloading one zone should neither start nor stop the boiler.
    3. No heating when every zone is unknown, or VT's decision is unknown (its helper neither on
       nor off), after the grace, and no working thermostat is there (§7) — unless a circuit run
       by other automation asks (exception 7). Reason: nothing can ask for heat (decision 3).
    4. The usual "off" while the boiler reports a fault that stops it (a known "on" held 5 min,
       provisional). Reason: the plugin follows the boiler's own logic.
    5. The lost boiler link: no write from the first step without fresh data, then a hand-back
       after 5 min — stand-alone, heating stops — or, for a relay, an alarm and no hand-back (the
       decision of 2026-09-25; §5 class 3). Meanwhile a stand-alone gateway's `CS` lapses within
       about a minute, so the boiler stops and starts again when the data return (an extra
       start), and a held command stays up to 5 min whatever VT asks.
    6. The outdoor cut-off (W33): above an outdoor temperature (default 20 °C, 10–30 °C; back at
       the threshold less a band of 0.5–3 K, default 1 K) central heating is held off whatever VT
       calls, frost calls included; hot water and a circuit run by other automation are not
       touched. Reason: the user's choice, as a makers' warm-weather shutoff, to save fuel on
       mild days. It compares the curve's effective outdoor value. The failed-sensor safeguard
       stays: after the curve's hour with no live reading, or after 6 hours of a source that
       reports nothing, the cut-off lets go and heating follows VT — a failed sensor never keeps
       a house cold. A stored value that cannot be used turns the cut-off off, with a repair issue.
    7. A circuit run by other automation that asks for heat: it heats whatever VT decides, VT's
       decision unknown included where no working thermostat is there (with one, the boiler is
       handed to it, exception 3; I8, decision F3). Reason: it may feed a tank. Never against
       the boiler's own fault, never in the recognition period's place (exception 1: no new
       decision), never in the least pause (exception 9), and through the outdoor cut-off
       (exception 6). With the limit of open valves on
       (exception 8) it waits for the rooms' valves, unless the user ticked that it has its own way
       for the water.
    8. The limit of open valves (W61), **the user's choice, the hold off at first**: "Start only with
       enough valves open" offers "No, alarm only", set at first, and "Yes, hold heating and alarm",
       which is this limit. The openings of the rooms' valves are added up in percent; a relay that
       is on counts 100 once its actuator had the time to open. Heating starts only once the sum
       reaches one number (default 50 %), and stops once it has stayed below a lower one (default
       25 %) for a set wait, or for 3 minutes where every valve is read and shut. While the limit holds, VT's call, frost calls included but for a room near freezing that lifts the limit (below), gives no heat,
       and no other circuit gets any. Only hot water, and a circuit with its own way for the water
       (exception 7), go on. Reason: a boiler that burns against nearly shut valves gets too little
       water, runs hot, and stops and starts again and again. The limit is no bypass, and it does not
       promise the least flow the boiler's maker asks for. The price: a room that calls alone and
       opens too little gets no heat, but for near freezing (below). It ends by itself once the valves are open
       enough. The binary sensor "Heating held" tells it, with its reason; after an hour with a room
       1 K or more short, a notice does.

       **The lock** is its hardest part. A valve that cannot be read counts as shut, at once: it may
       be shut, and the plugin does not guess. Where a room asks for heat, its valve cannot be read
       or never tells its opening, and the other valves are not open enough, heating is locked off
       **with no time limit**, but for a room near freezing that lifts the limit (below). The house may
       then cool down and its pipes may freeze.
       It is so by the owner's decision: whoever wants the boiler never to run against shut valves
       switches the limit on, and everybody else leaves it off. An alarm, "Heating locked: a valve
       cannot be read", says so after 2 minutes, with a repair at error level that names the rooms
       and the valves, and in words of its own where a room is near freezing. The lock ends by
       itself once the valve is read again and the sum is enough, once other valves are open enough,
       or once no such room asks. The plugin never lets go by itself because time has passed: the
       way out is the user's, a button in that repair that sets the option back to "No, alarm only".
       The limit then stays off until the user picks "Yes, hold heating and alarm" again. Stored numbers that cannot be used switch the
       limit off, with a repair issue.

       **Rooms too small to heat alone** (W66): the user may mark rooms, none at first. For the limit a
       marked room counts only together with others, so the boiler does not heat for it alone. Reason: an
       open relay counts 100, so without the mark one bathroom on a relay starts the boiler alone. The
       price: such a room waits, for hours on mild days, and gets no heat while the other rooms are off.
       Both lists are in the tab "Rooms and limits" (below).

       **Near freezing** (W67), **the user's choice per room** (the owner decided the switch for each room; that it is on for every room at first was told to him): a room
       that is below 7 °C, until it is back at 9 °C, asks for heat and has its own valve not surely
       shut lifts the limits: no mark counts, and neither the limit's hold nor the lock holds
       heating. VT, or Zone Boiler Demand, must still call: the plugin gives no protection from
       freezing. Reason: the mark and the limit protect the boiler, and a cold room is not theirs to
       steer; the owner, 2027-01-01. The price: the boiler may get hot and start often with a valve
       only a few percent open, and the low-flow alarm comes only where every valve is at 5 % or less,
       so between that and about 22 % nothing warns. Rooms that are always cold, or kept at frost
       protection, would lift the limits all winter: the user unticks them.
    9. The least pause after heating (W4), **the user's choice, off by default**: "Least pause after
       heating", 3 to 10 minutes, 5 when switched on. It counts from the step at which the plugin
       turns heating off, for whatever reason — VT's "off", the limit, the outdoor cut-off,
       "Stopped", the boiler's fault, a circuit that stops asking — not from the flame going out; a
       hand-back is no stop. Until it is over nothing starts: no room, no frost call, no circuit, a
       ticked one and a tank included. It never stops a burn, and hot water the boiler heats itself
       is untouched; the pause goes on counting under it. Reason: a boiler that starts again and
       again within minutes, in a house with relays or floor heating. Most boilers wait on their
       own after a burn (makers: 2.5 to 5 minutes from the factory): look there first. The price:
       rooms wait longer, in frost too; a tank waits up to 10 minutes; fan convectors cool in
       minutes. It replaces neither the limit of open valves nor the other way round, and no
       number of starts it saves is promised: that was not measured for any one house. It goes on
       through a restart, for its rest only. The binary sensor "Heating held" tells it, with its
       reason. A stored value that cannot be used switches the pause off, with a repair issue, and
       control runs.
    10. Only held valves call (W9), **only with the user's choice** "Keep the last valves open until
        the pump stops", off by default: while the plugin holds a valve open for the pump, every room
        is known and no other room calls, VT's call counts as its "off", with the usual hold of that
        "off" from there. Reason: VT still counts the
        held valve as an open one and would keep the boiler burning for a room that has asked for no
        more heat. The held room itself never calls. A circuit run by other automation that asks still
        heats. It lasts as long as the hold and the closing after it, which counts for 10 minutes at
        most: a valve that does not close by then is the alarm's, and holds no heating back. Nothing of
        it applies in the recognition period. The
        binary sensor "Heating held" tells it, with its reason.

    Frost protection and the activation delay were exceptions too until I12; both are VT's now:
    VT's frost preset or central mode makes a cold room call, and VT's central boiler waits its
    own delay before it turns the helper on (I12.8, I12.10). Such a frost call has no way of its own
    past exceptions 6 and 8.

    A hand-back the rules require — another controller, an internal error, the plugin's own
    monitor failing for 5 min, the boiler ignoring "heating off" from the start of the session,
    an exit — is not a decision about whether to heat: it returns the boiler to its own control or
    thermostat, and stand-alone it stops heating (§5). Anti-cycling, later, is to be decided
    against this principle (decision 13).
13. **Bounded learning** — every value the plugin adapts or learns by itself, now and in later
    releases, follows fixed rules that are not options: (1) a firm band around its starting
    point (the user's entry or the default), never left; (2) a limited rate of change, per hour
    and per day; (3) it moves only while every other criterion holds — comfort in every zone, no
    zone overheating, cycling not rising, every limit kept — and steps back when another one
    gets worse; (4) the aim is a "good enough" band, not an optimum: learning stops inside it;
    (5) it freezes in unusual conditions — hot water, data gaps, hand-back,
    extreme weather (the outdoor temperature below the design outdoor temperature, or changing
    faster than 2 K per hour; provisional); (6) at the band's edge it informs instead of
    pushing on — the starting point is probably wrong; (7) every learned value is visible and can
    be reset; values of a session reset at hand-back and at the end of the session; learned
    properties of the boiler (the lowest water temperature, once "apply" learns it, later) are
    kept, and reset when the user resets them or when an input they rest on changes; the user's
    own entry is never reset (decision 2, S-58). Pushing one quantity to its ideal can break
    another: warm one room, overheat the rest. (The user's decision, 2026-09-25.) The rule
    values — the band, the rates, the freeze conditions — are fixed; the only options are whether
    a learning feature runs (off / suggest / apply) and principle 8's tuning band (Low / Medium /
    High / Custom) (provisional). Each value shows its source — class default, the user's
    entry, measured, learned; the user's entry always wins over measured and learned values, and
    "apply" (later) moves only within the band around it (S-58). One learned value exists
    under control, with its own, narrower rules: the hold of VT's "off" (I12.23, I26.2) — a band
    of 0–180 s from the default 120 s, at most 30 s a day, worked out anew each day from the
    last 7 days; it is shown with its source in Control state (`vt_off_hold_s`,
    `vt_off_hold_source`), and has no reset and no switch (the owner's decision, 2026-12-21).

14. **The rooms get warm and the boiler stops** — the aim is rooms at their setpoints and a boiler
    that then stops until the next call. Both extremes are wrong: burning at the minimum around
    the clock because the rooms never get warm, and short cycling — some 30 starts an hour; a few
    starts an hour are fine (the owner's decision, 2026-11-29). A boiler that runs long while rooms
    take turns is fine; the same rooms calling for hours without a break is not, and the plugin
    says so ("Rooms keep calling": a room calling for 6 h without the boiler resting, the same
    rooms below their setpoints by 0.5 K or more — more than a room controller's normal swing — or at VT's full
    demand, all that time; the fixed-values table gives the sources). "Calling" here is
    never "a valve open": a room a PI controller holds at its setpoint opens part of the time.
    Whether the boiler stops once the rooms are warm is VT's central boiler's decision (principle
    12): VT counts a valve held part open as an active device, so with a threshold of one device
    the boiler hardly stops — the plugin shows how long since the boiler last stopped (a rest:
    nothing asking for heat for longer than one room-control period, I20.1; a flame-off while the
    call stands is the boiler cycling, never a stop), and how much of the last day some room was
    active and VT called. VT's own
    thresholds and count are not in `vtherm_api`, and the plugin never reads them: the Smart Boiler page
    shows VT's two threshold entities, picked in the settings, and lets an administrator change
    them through Home Assistant's own `number.set_value` (I14.12, the owner's note 30). With the
    limit of open valves on, the boiler also stops once the valves are nearly shut, whatever VT
    says (principle 12, exception 8); with the least pause on, it does not start again before the
    pause is over (exception 9).

## 4. User levels

| Area | Regular user | Power user |
|---|---|---|
| Wizard | first, how the boiler is connected (the boiler class follows from it), the control mode (no default), the heat source and the boiler type with its technology — condensing, low-temperature or standard (the owner's decision of 2026-11-30; condensing, yes or no, before) — and the hot-water priority (I6, `docs/en/development/plans/plan-i6-connection-setup.md`); with full or on/off control the control items in the setup too — the control device, the boiler water temperature, the control behaviour, the alarm reactions, each one form shown where it applies (I8 H); the curve's slope and shift are changed on the Smart Boiler page, starting from a default (I14.12) —, control still off (decision 11 of I6; switched later in "Control mode", I11); the "Boiler interface" item — the MQTT topics, the gateway where more than one is set up, the gateway topology and what is wired to the gateway's thermostat terminals (decision 1), the restart indicator, only what the connection and the mode use (I8 D2) —; the read-backs among the boiler signals (I8 D3); circuits — each its own menu item, named, up to four, removed by a tick; with one circuit every room VT marks is in it, and its form asks only which rooms have underfloor or convectors; with several, each lists the rooms it feeds and of them those with underfloor and convectors, and of a room it feeds only in part that room's devices — a room in two circuits is in each by its devices (I8 F1, F2, F4; I8.8c; I12.11) —, the outdoor temperature at the hardest frost (the curve's point with a curve; with the design load otherwise, I8 E3) and the water-pressure limits from the boiler's manual; on the entity and relay paths the tick "the boiler has its own room controller" (answers F, M); on the relay path the relay's own settings and the tick "this is a separate relay contact, not a setting stored in the boiler's memory" (answer G); on ESPHome the tick "safe start values and a short API `reboot_timeout`" (decision 3 of I6) | every profile field, measured values, building load from own calculation |
| Assessment | a boiler diagnosis: fine, worth a look or not enough data, each reason in plain words (I15.3) | all metrics, per outdoor-temperature range, raw cycle data |
| Control | off by default; once enabled, control runs automatically in the chosen mode; curve changes: suggestions (default) or automatic within a preset band (Low / Medium / High) | Custom band, per-parameter overrides, manual edits of learned values, reset to profile |
| Alarms | sensible default reactions | thresholds per alarm; a reaction only where decision 7 allows one (§7) |
| Diagnostics | hidden | model parameters, confidence, sample rejection reasons |
| The boiler's own pauses | **Gives no heat** is off in them, as before | the switch **Count the boiler's own pauses** (**Heating**, off by default), shown where control is set up, the flame and **Pump running** are picked and hot water is known off; with it, the reason `boiler_pause` and the attribute `boiler_pauses` |
| The limit of open valves | **Start only with enough valves open** in **Control mode**, a choice: **No, alarm only** (at first) or **Yes, hold heating and alarm**; with the second it shows its numbers, each with a start value; shown only where VT asks plugins about its boiler (from VT 14) | the same |
| The least pause after heating | hidden | **Least pause after heating** in **Control mode**, off by default, with **How long the pause lasts** (3 to 10 minutes, 5 when switched on); shown where VT asks plugins about its boiler (from VT 14), or where one is stored |
| The last valves held open for the pump | hidden, but shown once it is on | **Keep the last valves open until the pump stops** in **Control mode**, off by default; offered only where it can act: VT 14 or newer, no bypass or low-loss header ticked, and a room with a valve VT regulates in percent |
| The Smart Boiler page and cards | the page in the sidebar (on by default, a setting hides it) and five cards — status, schematic, curve, the last 24 h, the burner's modulation; everyone sees them, only an administrator changes anything there, after confirming, through the settings' own checks (I10, the user's decisions of 2026-11-18) | the same; the ramp and the decision interval are changed from the page at the advanced level only (I14.12) |
| Learning | control uses one learned value, the hold of VT's "off" (principle 13); later learning on within safe bounds | pause and resume, the tuning band (principle 13), learning windows |

Switching advanced → simple offers "restore advanced settings to defaults" (unchecked by
default). It never touches learned values; those have their own "restore profile defaults"
button.

Boiler profiles — with "reset to profile" and "restore profile defaults" — come later; until
then the boiler class gives the defaults.

## 5. Hardware, circuits and zone algorithms

### Boilers — any boiler that talks to HA

What the plugin can do depends on what the integration can write:

| Class | Examples | Scope | From release |
|---|---|---|---|
| 1. Flow setpoint | OpenTherm (OTGW, DIYLess, ESPHome), EMS-ESP, some ebusd | full | 0.2 |
| 2. Curve parameters only | BSB-LAN, ViCare | suggestions only (S-56) | later |
| 3. On/off | a relay on the boiler's room-thermostat terminals, or a boiler thermostat entity switched between heat and off | heating on and off as VT's central boiler decides, with the plugin's safeguards | 0.2.2 |
| 4. Read-only | any | monitor | 0.2 (built as 0.1) |

- Reading works with any integration: the user maps each signal to an entity in the config flow;
  capabilities follow from the filled fields.
- Control mode, one at a time, the user's choice: **flow setpoint** (from 0.2) — the plugin
  decides the water temperature from its curve and writes the setpoint; **on/off** (from 0.2.2,
  a relay); **thermostat-like** (later) — the plugin switches heating on and off with VT's
  decision and sends the boiler the room temperature and setpoint, or their difference, of
  the zone asking for heat that lacks most, and the boiler's own regulation decides the water
  temperature; in this mode the plugin changes neither the curve nor the water temperature. It
  needs a device that takes these values (OpenTherm ID 24 / 16 through built-in support, or
  entities the user picks), and a boiler that uses them (§5, "The thermostat-like mode").
- Writing (from 0.2), in this order: (1) a writable entity the user picks — any integration,
  including entities the user made; (2) built-in support for devices without such an entity —
  first OTGW, through `opentherm_gw` or its firmware over MQTT; (3) from 0.2.2, a relay for an
  on/off boiler (class 3); (4) otherwise monitor only, with the reason shown.
- **The connection** (I6, `docs/en/development/plans/plan-i6-connection-setup.md` decisions 1–5;
  provisional): the setup's first panel asks how the boiler is connected, and the answer sets the
  boiler class (what the connection can do), the write paths offered, the write types and the
  hand-back offered, whether a heating switch is required, and the entities suggested; a control
  section that does not fit the connection, or a topology other than "virtual" on ESPHome or
  EMS-ESP, is blocked.

  | Connection | Write path | Write types | Hand-back | Heating switch | Class |
  |---|---|---|---|---|---|
  | OpenTherm Gateway (integration) | `opentherm_gw` | fixed (`CS` expiring, `CH=` held) | the safe hand-back | built in | flow setpoint |
  | OTGW firmware over MQTT | `otgw_mqtt` | as above | as above | built in | flow setpoint |
  | ESPHome OpenTherm | entity, virtual | held, held (offered) | a value (offered) | required | flow setpoint |
  | EMS-ESP | entity, virtual | setpoint expiring (offered) | the device's timeout, 1 min (offered) | not needed: "off" is its setpoint 0 | flow setpoint |
  | Relay | relay | — | its rest state | — | on/off |
  | Another writable entity, such as the boiler's Wi-Fi module or the manufacturer's integration | entity | declared by the user | chosen by the user | required | flow setpoint |
  | Another integration, read only | none | — | — | — | read only |

  - ESPHome: the ESP keeps the last setpoint and CH enable until it restarts (its API
    `reboot_timeout`, 15 min by default), then its configured start values; control needs the
    user's tick that those are safe and the timeout short (a blocker without it). The user guide
    gives a sample configuration, with `force_update: true` on the sensors; a numeric sensor that
    never repeats an unchanged value in a run's first six hours is named in a repair issue.
  - EMS-ESP: "off" is setpoint 0, its own documented "Force Heating Off", written every 30 s as an
    expiring value — decision 11 of `docs/en/development/plans/plan-0.2.2.md` lifted for EMS-ESP alone (the user,
    2026-10-08), and only with the setpoint declared expiring, so that a stopped Home Assistant
    leaves the boiler on its own control within about a minute. A 0 the boiler ignores from the
    start blocks control and hands back, as answer O does for a heating switch. What the pump
    does at 0 is not known; the texts say so.
  - A cloud service (the user, 2026-11-22): a write target whose integration's manifest says
    `cloud_polling` or `cloud_push` is refused in the forms and blocks control, whatever the
    connection; it can still be monitored. Without internet there is no hand-back, and the calls
    are limited (Viessmann's free tier: 1450 a day, of which Home Assistant's polling takes 1440).
    A helper or an MQTT bridge in front of a cloud does not show.
  - An entry made before I6 has none of these answers and works as before: no new blocker; the
    options offer the panels, pre-filled from the stored write path where it names the
    connection.
  - The boiler's Wi-Fi module or the manufacturer's integration (T11 of the device templates, the
    owner's decision of 2026-12-05) is no longer a choice of its own: it differed from another
    writable entity only in the class's default. An entry that chose it keeps it and works as
    before: read only unless full control is chosen; the first panel shows it as another
    writable entity.
- **The heat source and the boiler type** (I6, decisions 7 and 8): gas (natural or LPG), oil,
  electric or other — pellet and biomass later — decide which fields, signals and alarms apply
  (an electric boiler has no flame, flue gas, condensing or gas: its flame signal reads "heating
  on"; oil has no gas meter). The boiler type has the standard names — single-function with or
  without a hot-water tank, combi, combi with a built-in tank — then condensing (gas and oil
  only) and, for every boiler that heats hot water, whether hot water has priority (default) or
  not; without priority hot water neither turns "gives no heat" on nor marks heat unavailable to
  the zones.
- Control is enabled only with a known way to hand control back, chosen by the user: for built-in
  OTGW the safe hand-back below; for a picked entity a value, declared with its effect (the
  device's own control resumes, or heating stops) and done only once read back, the device's own
  timeout, or a switch with a declared write type (a persistent one is not used, P-40); for a
  relay its rest state. Monitor mode is not a hand-back method (S-59). What hand-back leads to
  depends on the topology.
- **The safe hand-back** (the user's decision of 2026-09-26/27), in this order, one part after
  another at once, each tried whatever the others do, waiting for no read-back and not for the
  water to cool (provisional): (1) the water to the lowest water temperature set; (2) heating
  on where the boiler returns to a thermostat or its own control — on a gateway always `CH=1`,
  which only clears the plugin's own `CH=0` (stand-alone, `CS=0` still stops heating); a heating
  switch on an entity path is not turned on where the declared effect is "heating stops" (S-27);
  (3) the release — `CS=0` on a gateway, the hand-back value, the external-control switch off,
  or the timeout. A relay goes to its rest state instead. The same order is followed when the
  plugin steps aside from another controller (§7, answer H): every target is handed back, even
  one the other controller holds, each part written once.
  - Not made at one exit: a settings save while control heats through a setpoint that lapses by
    itself within a minute — an OpenTherm Gateway whose setpoint is written as expiring and whose
    release is the hand-back (stand-alone with nothing on the thermostat terminals, or with an
    OpenTherm thermostat), or a picked entity (EMS-ESP's included) with an expiring setpoint, the
    timeout as its hand-back, no heating switch or an expiring one, and a timeout of one minute —
    where the saved settings keep control on, on the same write path
    and connection (§7). The new run takes control up within the lapse; if it does not, the
    boiler's own control returns within the lapse (on a stand-alone gateway, heating stops). The
    gateway's `CH=` never lapses.
  - Where a target is declared held (the device keeps the last value it was given: ESPHome,
    DIYLess and the like; not EMS-ESP's `selflowtemp`, which expires within about a minute) and
    the release is not confirmed, the boiler stays at the lowest water temperature: an alarm
    rises at once, and the release is retried every minute until it is confirmed.
  - A target another controller takes after the hand-back counts as handed back, with no retry:
    the setpoint when a steady foreign value holds for 2 retries (3 where hot water is not
    known; nothing is judged during a hot-water draw or for 2 min after it) — counted only once
    the plugin's hand-back write to it got through in this debt, and not while a trace of an outage
    of its device, or a restart, seen since that write says the device lost it (a held master
    restarting during the hand-back comes back with its own start value: J4's F7); a two-valued
    target (the
    heating switch, the external-control switch, a relay after a hand-back other than a step
    aside, provisional) when its hand-back state was read back once and then changed without
    a trace of an outage. Before that it stays owed and is retried. This changes "retried every
    minute until it is confirmed" for that case only.
  - Where the hand-back value of a held target is declared "the device's own control resumes"
    (or the boiler's own room controller takes over), a value other than the one written is the
    expected result, not another controller (J4 finding F27, 2026-11-30): the release is shown
    as on an expiring target — the hand-back value, or a value more than 0.5 K from both the
    plugin's last value and the lowest water temperature just written, reported after the
    command — or by such a value held steady at 2 retries (3 where hot water is not known, the
    same pause for hot water). Either counts only once the hand-back write got through in this
    debt and with no trace of an outage or restart since (F7). No
    `hand_back_taken_by_other` is raised for such a target; a device still at the lowest water
    temperature or the plugin's value is retried as above.
  - A missing or `unavailable` target means the hand-back failed: Home Assistant drops such a
    call without an error. An `unknown` target is written, and counts only once it is read back
    (S-28). An entity with `assumed_state`, or with no report independent of the plugin, is
    "unconfirmed" and says so (S-09).
  - A timeout hand-back is released when the read-back is back within 0.5 K of the session's
    baseline, or once it is more than 0.5 K from both the plugin's last value and the lowest
    water temperature just written (a device whose own value moves). The form asks the device's
    timeout with this method; the check counts from the last write, and `hand_back_failed` rises
    3 min after that timeout without release. It writes no retries, and until then it stays owed
    and is shown (S-20; decision 5 of `docs/en/development/plans/plan-0.2.3.md`; provisional).
  - The hand-back value is exempt only from the lowest water temperature: the circuit's maximum
    and the highest water temperature still apply (S-21). "Off" is refused within 0.5 K of a
    hand-back value declared "the device's own control resumes" (S-49). Once handed back, the
    boiler's or the wall thermostat's own maximum is the only one: an unmixed underfloor loop
    rests on it, as the relay texts say.
  - An owed hand-back can be settled by hand: its repair issue comes up at once for a unit
    without the control entities, or where the options that took the boiler could not be read;
    otherwise once the hand-back has failed, and for good when the entry unloads owing it (within
    a minute of a start the issue the last stop left stays as it was). The user confirms that
    the boiler runs on its own control again; the plugin then forgets the debt and stops
    retrying (S-45).
  - Removing the entry: Home Assistant offers no veto. The plugin makes a last attempt and, if it
    fails, raises a persistent repair issue (S-54).
- Class 2: suggestions only; the plugin writes no curve parameters, as they are persistent
  (S-56).
- Class 3 — the relay (from 0.2.2, as VT's own central boiler works; decision 13): without
  anti-cycling timers or a starts cap, which VT's central boiler does not have either. The limit of
  open valves (§7, off by default) works here as on the water path, with its two times: the opening
  time of a room's actuator and the wait before the stop. So does the least pause after heating
  (§7, off by default): the relay stays off in it.
  - The write path "relay" is a switch, or a boiler thermostat entity switched between heat and
    off; an `input_boolean` is refused, as it confirms nothing. The water-temperature parts
    (curve, limits, ramp) do not apply and are hidden.
  - The plugin cannot read the relay's own settings, so the form asks for them as the user's
    declaration (the defaults provisional): the tick "this is a separate relay contact, not a
    setting stored in the boiler's memory", without which control does not start, with a blocker
    naming the reason (answer G); its state after a power cut (off / on / last / I don't know;
    default "I don't know", treated as "maybe on"); its own switch-off timer (none / its length,
    10–120 min — a shorter one is refused, and one stored shorter is read as "I don't know", with a
    warning in the log (decided by the user 2026-10-03) / I don't know; default "I don't know",
    treated as "it may have one"); whether it reports its state (yes / no / I don't know; default "I
    don't know", treated as "no" — an entity with `assumed_state` always counts as "no"); the repeat
    interval, 10–300 s, default 300 s.
  - Flame and flow are optional for the whole entry; water-temperature control gets a blocker
    where either is missing.
  - The link is the relay: available and, where it reports, in the commanded state. A relay out
    of reach raises, after 5 min, the alarm "relay unreachable" and a repair issue, and gets the
    command again when it returns; no hand-back is attempted meanwhile, as it could not arrive.
    For relays this departs from "a lost link hands back" (2026-09-25).
  - Its own reported state confirms the relay, not that the boiler heats — an exception to "a
    read-back from the written entity confirms nothing". An `assumed_state` entity confirms nothing.
    The state is checked every 5 min (provisional) and the command sent again on a mismatch
    only; a relay that reports no state gets blind repeats — its command, on or off, every
    repeat interval — and is shown as "controlled without confirmation"; one that reports its
    state and may have a switch-off timer has "on" renewed and "off" never repeated. With a
    declared timer length, "on" is renewed every min(timer ÷ 2, repeat interval), and a
    switch-off within 60 s of a whole multiple of the timer, at most 3×, since the "on" that
    started the on-period or since the last renewal is the timer's lapse, answered with "on" and
    not counted; any other switch-off is a change seen on the relay, under answers C and N below
    (decision 6 of `docs/en/development/plans/plan-0.2.3.md`).
    With "I don't know", a switch-off at least one repeat interval after the on-period's "on" is
    answered with "on" too, but counted as a restart the relay did not report (answer N):
    the fourth within 24 h makes the plugin step aside (provisional; Z4-02). Switch-offs
    recurring the same time into the on-period, 9 min or more (10 min, a measurement up to a minute
    short allowed) — within 60 s, or a whole multiple up to 3× — are the relay's own timer:
    answered, no longer counted, and a warning issue asks the user to declare it; shorter regular
    switch-offs are never taken for it, as each would start the boiler again: they count toward
    answer N, the fourth within 24 h makes the plugin step aside (its rest state once, latched), and
    the latch's error-level repair issue says the relay switched itself off about every N min and to
    set its timer to at least 30 min or switch the timer off (decided by the user 2026-10-03); the
    on-period counts from the "on" that started it — the plugin's, or the relay's own later switch
    from off to on as Home Assistant showed it; a return from unavailable or unknown is no such
    switch and does not move it (provisional; Z4R-02, Z4R2-01). Once recognised, the relay's own
    timer is renewed as a declared one, "on" every min(its length ÷ 2, repeat interval); its length
    and the day's switch-offs compared with it are stored with the relay, so a restart, an options
    save or a link drop forgets neither, and a switch-off at that age into an on-period the plugin
    saw start is never counted toward answer N (one after a power cycle, an unplanned restart or a
    reload is counted once, Z4R3-04); they are dropped when the relay or its timer answer changes.
    The warning says that an automation switching the relay off that long after "on" (a "maximum run
    time") looks the same (Z4R2-02, Z4R2-05).
  - Changes seen on the relay follow §7's matrix (rows R1–R9): a relay found in another state
    after a power or link loss, with a trace of the outage, is sent the command again (a lost
    command), and 3 of these within 24 h raise the information warning "commands lost"; they
    never lead to stepping aside. A relay found back in its declared power-cut state with no
    trace (row R2a) is sent the command again too and is the restart that counts: 3 within 24 h
    raise an information warning, and a fourth within 24 h counts as another controller. With
    the power-cut state declared "last" or "I don't know", a change while it stayed available is
    a possible restart in the same way, up to 3 times within 24 h. Otherwise a change to another
    state while it stayed available — an automation, a person, its own button — counts as
    another controller: rewritten once, then the plugin steps aside, never fighting (answers C,
    D, N).
  - A reporting relay that has shown the plugin's command in this session, and then does not show
    it over 3 checks running (about 15 min; provisional), has stopped taking commands: an
    error-level repair issue; where the command is "off", control is also blocked and the relay
    handed back, as answer O does, and the notification says the boiler may keep heating; where it
    is "on", the issue says the house is not heated, and the command is sent again at each check.
    A relay that shows the command and then goes back is a change seen on the relay, as above
    (decision 6 of `docs/en/development/plans/plan-0.2.3.md`).
  - At hand-back the relay goes to the rest state the user chooses: "off" by default, "on" only
    when the user chose it, with its risk text; a notification rises when "off" leaves the house
    without heating while a zone calls. Stepping aside sets the
    relay once to its rest state, then leaves it alone (answer L); nothing returns control by
    itself, for relays or otherwise. The hand-back never switches a relay on otherwise.
  - A planned restart of Home Assistant: the rest state at the stop, then the last command
    restored at once at the start.
  - Optional proof that the boiler heats — a flow-pipe temperature, the boiler's electric power,
    the gas meter — is information only, judged within 30 min after "on" (provisional);
    without it the status says "controlled without confirmation that the boiler heats".
  - Moving over from VT (I12.8): VT's central boiler stays and keeps deciding when to heat; where
    its commands switch the boiler's relay today, the user picks that relay in the plugin and
    points VT's commands at the helper. While they switch anything but the helper, control is
    blocked and a repair issue names what they switch. Nothing is pre-filled from VT's settings:
    the pre-fill of the relay, delay, repeat interval and thresholds, and the wait for VT's
    restart (decisions 7 and 9 of `docs/en/development/plans/plan-0.2.3.md`), went at I12.8.
  - The setup texts give facts, no wiring advice (I8 C4): if Home Assistant stops, the relay
    stays as it was, and it can be switched by hand in its own app or page; a relay in the
    boiler's power supply also cuts its pump overrun and frost protection; the room-thermostat
    terminals may carry mains voltage; a Zigbee relay may look available long after it dies;
    the relay's own switch-off timer, renewed by every "on", is set only once control starts —
    whether a Shelly's timer restarts on a repeated "on" is not documented.
- Control serves any number of circuits fed straight from the boiler, with any circuits behind a
  fixed valve, run by other automation or behind a mixing valve the plugin runs, and at most one
  circuit the boiler mixes itself (a second heating circuit of the boiler: OpenTherm CH2, EMS-ESP
  HC2 to HC4), up to four circuits in all (I8, decision F6; I28; W32). A circuit the boiler mixes
  is set only over ESPHome and over EMS-ESP without a control unit of the boiler (below); every
  other connection is refused, with its reason in Control state, and the monitor runs on.
  The boiler's water is the highest water among the groups that call (the makers' rule — Siemens
  LMS14 §6.12.5, Kromschröder E8, Wolf MM, Viessmann). A group is a circuit, or the floor rooms
  that share a circuit with radiators and have water of their own. Each group has one of three
  choices of water: the main curve, a curve of its own, or a fixed temperature. The need of a
  circuit run by other automation stays exact where it has no mixer, and the higher of it and the
  chosen water is taken. Behind a mixer, a fixed valve or the boiler's own mixing, the boiler's
  water is the group's water plus the excess (below). A fixed valve with no water of its own
  sets no lower bound, standing open while the water is at or below its setting (the user's
  decision of 2026-10-14: a mixer or valve need not mix all the time).
- **Whose water caps the house:** the highest water of every circuit fed straight, or run by
  other automation without a mixer, caps the boiler's water for the whole house (70 °C where
  empty), and the lowest of them holds, with the boiler's maximum. A circuit behind a fixed
  valve, a mixer or the boiler's own mixing is guarded by them, and its too-hot alarm tells (the
  user's answers of 2026-10-12). A circuit behind a mixing valve the plugin runs is guarded by
  its own maximum, which caps its target and its valve, and by its valve's safety (below).
  Several circuits fed straight, and a circuit run by other automation, need an answer for each
  one's water first (the repair "Say which water the heating circuits get"): until it is given,
  control stays off for the first, and works as before for the second.
- **Who calls** (W32, R1): a room calls where VT says it calls for heat. A regulated-valve room
  with the "heating" action counts too, for the water and in what is shown, not for the boiler's
  start; cooling never counts. Such a room, outside the modes "auto" and heat_cool, calls only while
  the share VT gives it is above 0 (W61): VT 14's own rule, held on every VT and with every option
  off. An open valve at a share of 0 is no call; a share not known changes nothing. A room VT gives
  nothing for does not count; after 10 minutes a repair names it. A head that is unavailable
  does not call. A room left outside the boiler on purpose never calls; its valve still counts for
  the limit of open valves (§7), as water does flow there. A room on two circuits
  calls for both. A room whose valve the plugin only holds open for the pump (W9, §7) does not call
  and claims no water, and the limit counts its open valve for nothing.
- **The hold** (W32, R5): a group keeps its claim for 15 minutes after its last call, or one VT
  cycle of its slowest room, where that is longer (the owner, 2026-12-24, after the simulator;
  it replaces 30 minutes or two cycles). The water falls once the higher claim has expired,
  through the ramp, or at the fall's own rate where one is set (below). It rises through the ramp
  too, except when a new group begins to call (W55): the setpoint then goes at once to 2 K below
  that group's water (its need, with its excess), and the ramp does the rest. A group is new when
  it calls and is not remembered: it is remembered from its first call until it neither calls
  nor is held, and the memory is kept at every step that commands a setpoint. Never down: a new
  group that needs cooler water changes nothing. Every cap holds first. Only a group that claims
  the boiler's water counts: a circuit of other automation not yet answered for, a rise of its
  need, a change of the curve, the outdoor temperature or the correction, and a lifted cap go
  by the ramp. Beside a circuit behind a mixing valve the plugin runs, a joining group goes up at
  once only where that valve can follow in the same step (W58, below); else it rises by the ramp:
  in the bench's worst case a leap of 16 K, the valve not following, kept the mixed water above
  that circuit's highest water + 2 K for up to 120 s, and the valve's safety would close it. After a pause it
  starts at the calling group's own water, with no ramp. While nobody calls, the water waits at the main curve, or at the highest
  own water plus the excess where no group takes the main curve. A held claim never starts the
  burner. "Stopped", the boiler's own fault, the outdoor cut-off holding, the limit of open valves
  holding (§7; not while only a relay's actuator is still opening), control switched off
  and a hand-back end every claim. The least pause does not: it is part of an ordinary start, so
  no mixing valve closes and opens for it.
- **The fall's own rate** (W55, the owner's decision of 2026-12-26): the field "Floor curve
  ramp", 0.1 to 10 K a minute, one value for all circuits, no default. Empty, the fall goes by
  the ramp. The ramp governs other things too, so this fall has a setting of its own. It begins
  when a group that needed warmer water than the target neither calls nor is held any more, and
  the setpoint is above the target. It runs at its own rate towards the target of the moment,
  whatever moves that, and ends when the target is reached, at a pause's start, a cap that
  applies at once, a fault, a hand-back or a new session. Everything else falls by the ramp: the
  curve, the correction, a need, a circuit without a group, a valve closed for safety while its
  hold runs, the last 2 K of a rise, and a fall already running by the ramp when a cooler
  group leaves. The field is shown, and read by control, only where a group beside the main
  curve's has water of its own: a circuit or its floor rooms, a mixing valve the plugin runs, a
  circuit of other automation answered for; not on a relay and not for ESPHome's second circuit
  alone. Where it is shown, a stored value outside the bounds keeps control off with a repair;
  where it is hidden, the stored value is kept and not read. Too high may make the boiler cycle
  (assumed: no run over days looked at a faster fall); too low keeps the water too warm for
  longer.
- **The excess** (W32, R3): the field "Excess of the boiler's water", 0 to 20 K in steps of
  0.5 K, added once to the water of a circuit behind a mixer. It starts at 5 K behind a
  motor-driven mixer and a mixer of other automation, and at 10 K behind a fixed thermostatic
  valve (the owner, 2026-12-24; it replaces the fixed 5 K of 2026-12-09). The boiler's water
  never passes the caps above. Where a cap is under a mixed circuit's highest water plus its
  excess, a repair warns that the circuit may stay short on the coldest days.
- **A circuit behind a mixing valve the plugin runs** (I28, the owner's decisions of 2026-12-09;
  every value checked against the literature the same day, [literature](literature.md), "A
  circuit behind a mixing valve"). The owner's example: at 0 °C outside the radiators get 45 °C
  and the floor 30 °C; the boiler gives the water the warmest calling circuit needs, and the valve
  mixes the floor down to its own.
  - **Its target:** one fixed temperature (20–70 °C), or a curve of its own — a slope (0.2–4.0;
    to start, the slope its rooms give, 0.5 where all are underfloor, else 1.2) and a shift (−15
    to +15 K, 0 to start), both set on the Smart Boiler page as the main curve's (I14.12; the
    owner's decision of 2026-12-10), with the main curve's form and bend — on the house's one effective outdoor temperature (§7). It needs its
    highest water temperature, and its target never passes it. Without an outdoor temperature its
    curve takes the design point, −15 °C, as the main curve does. The slope to start is stored once,
    at the first save that knows the circuit's rooms, also the only circuit's, and never follows
    the rooms after it. Where a circuit with a curve of its own, of this type
    or another, would start from the underfloor slope and holds one above 0.6, its form warns once
    for that slope and changes nothing (the owner, 2026-12-30).
  - **Its drive**, one of two (the owner's answer 1). **A — a controller that takes a target
    temperature** (a `number`, an `input_number` or a `climate`'s temperature): the plugin writes
    the circuit's target in the entity's own unit, within its limits and on its step, never above
    the circuit's maximum. It writes a change of at least 0.5 K (or the entity's step where that is
    larger), ordinary writes at most once a minute, a held target again every 5 minutes, and a
    safety write at once. The controller runs the valve. **B — a valve that takes a position**,
    0–100 % (a `number` in % or a `valve` with a position): the plugin runs the valve's loop on the
    mixed water — an incremental proportional-integral loop every 30 s, 2.5 % per K, an integral
    time of 240 s, a neutral zone of ±0.5 K; it opens by 5 % and closes by 20 % at most per step,
    and writes no move under 1 %. It regulates while the circuit claims the boiler's water, closes
    once that claim has expired, holds still while the boiler is commanded off, and starts each new
    call from closed. **C**, a three-point actuator on two switches, is not built (answer 1). The
    circuit's pump stays the installation's (answer 2).
  - **Its valve as the boiler's water rises at once** (W58, the owner's decision of 2026-12-26):
    where a group joins and lifts the setpoint by 3 K or more, a valve that takes a position partly
    closes in that same step, to a position for the warmer water. It is worked out from the boiler's
    measured water, the new setpoint and the circuit's target, with the return assumed 5 K below
    that target. It is never wider than the valve stands. The valve stays there for 2 minutes of
    the command to heat, then the loop goes on. For the next 10 minutes it opens faster while the
    mixed water is more than 1 K too cool and the boiler's water has come. A smaller rise goes at
    once too, and the loop runs as usual.
    The ramp stays where even one such valve in the house cannot follow: drive A; hot water now or
    in the last 2 minutes; no fresh reading of the boiler's water; a reading not lower than 1 K
    under the new setpoint, or more than 1 K cooler than the mixed water; a valve unavailable, its
    last write failed, closed for safety or still in its 2 minutes; a circuit that claims no water,
    its valve closed for less than 240 s. The safety below works all the time, and the floor's own
    limiter is still needed.
  - **Its valve while hot water heats, and water far too warm** (W58, the owner's decision of
    2026-12-29; drive B only; the rules are on only where hot water has priority, except the last).
    While hot water heats, or did within the last 2 minutes, the valve only closes and stands no
    wider than the position of a wide-open valve for the boiler's measured water (the circuit's
    target, the return assumed 5 K below it, a power of 0.6 for the valve's curve). Hot water is
    believed for 20 minutes and 2 of tail; then, while the signal lasts, the valve may open up to
    1.5 times that limit, and after 2 hours it is free. Once it may open again, the loop's integral
    time is 48 s, as after a rise, from the 22nd minute of a long hot water and for 10 minutes after
    any hot water. With or without hot water, mixed water more than 3 K above its target (less where
    the highest water is near the target) closes the valve by a share of its position, at most 10 %
    a step. Without a reading of the boiler's water the valve does not move, the safety apart.
    `rule` in Control state tells which of the six holds the valve. The values, and which of them
    rest on the simulation alone, are in the table of the plugin's own values (below); **no maker
    sets a valve by the boiler's water**, and no measured house backs the rules.
  - **Its call and its claim:** a circuit calls where one of its rooms calls (VT's decision per
    room). It claims the boiler's water while it calls and for the hold above (the owner's
    decision "no swinging water"). A circuit's own valve still follows its own target. With only
    circuits that have water of their own claiming, the water is their highest target plus the
    excess (reason `mixing_only`), with no correction. The rules of the groups above hold.
  - **The excess:** the field above, on the mixed circuit's target (5 K at first: the owner's
    answer 3 of 2026-12-09, the makers' most common factory value). Where the cap of the boiler's
    water — the boiler's maximum, the straight circuit's — is under a mixed circuit's highest
    water plus the excess, a repair warns that circuit may stay short on the coldest days (Wolf
    MM: the boiler's maximum at least the mixed circuit's maximum plus its margin).
  - **Its safety, for both drives** (I28.4): the mixed water's sensor is the circuit's own flow
    sensor, after the valve — never the boiler's flow. It is read as every water sensor (°F
    converted, a value outside −20 to 110 °C unknown) and judged by the boiler's flow's age limit.
    The mixed water above the circuit's maximum by 2 K for 60 s closes the valve (B: 0 % at once;
    A: the entity's lowest, 10 °C where it tells none) and raises the alarm "mixed water too hot"
    until the water is back at or below the maximum. Still that hot 180 s after the close — one
    valve run time of 120 s, and the 60 s —, the valve does not close: the boiler's water is
    capped at once at that circuit's maximum, with the alarm "mixing valve does not close", until
    the mixed water is back at or below it (Wolf locks the boiler when its mixer does not close).
    The sensor lost — unknown, unavailable, not a number, out of range or past its age limit —
    closes the valve at once, with the alarm "mixed water's sensor lost". A circuit closed for
    safety claims nothing. The alarms inform and rise only while control holds the boiler; the
    boiler's control goes on.
    A drive that cannot close the valve holds the boiler's water at the circuit's maximum the same
    way, without the 180 s wait. A: the controller's lowest temperature is above the circuit's
    maximum, so no temperature at or below the maximum can be set there. The water is held at
    once when the mixed water is too hot, or when its sensor is lost while the controller shows a
    target above the maximum or has never shown one. The controller's lowest is still written
    where it shows a higher target, never where it shows a lower one: a close never opens the
    valve. A repair issue names the controller once the range has been wrong for a minute while
    control is on. After too hot water, the hold ends when the water is at or below the maximum
    and the controller shows a target at or below it; a lost sensor does not end it, whatever the
    controller shows (the water ran too hot with that target). After a lost sensor, it ends once the
    controller shows such a target, or once the sensor is back and the water is at or below the
    maximum. B (W60): a safety close sends 0 % whatever was
    written last, and again every 60 s while it lasts; one that failed goes out once the valve is
    back, also where its circuit claims nothing by then. While the sensor is lost, the water is
    held the same way once, for 180 s, the close has not gone out or the valve's last reported
    position has been above 5 %. An unavailable valve keeps its last known position; one that never
    reported any does not count as open, and where the last position written was 0 %, a close that
    fails starts no hold by itself. The hold ends once the close is out and the valve reports 5 % or less, or the sensor is
    back. A valve somebody opens while its circuit claims nothing stays as it is until the mixed
    water is too hot or its sensor is lost.
  - **The floor's own safety limiter is required:** EN 1264-4 asks every water-heated floor for a
    safety device independent of the control, working without power too, that cuts the floor's
    heat; the makers make it a condition. A circuit with an underfloor room is not controlled
    until the user confirms one is fitted (blocker `mixing_floor_limiter_not_confirmed`). Nothing
    of the plugin's safety replaces it. For a floor the form offers 45 °C as the highest water,
    mastic asphalt's limit; cement and calcium-sulphate screeds allow 55 °C (DIN 18560-2 with
    EN 1264-4). Above 55 °C the form asks once for a confirmation, as for an unmixed floor (I22.18).
  - **Blockers** (the form refuses the same): `mixing_incomplete` — a setting missing: the
    highest water temperature, the target, the fixed temperature, the mixed water's sensor, the
    drive or its entity; `mixing_entity_in_two_roles` — the sensor or the drive's entity in
    another role: the other field, another circuit, a boiler signal, an entity control writes or
    reads, a room or a room's device; `mixing_on_relay` — the relay sets no water temperature;
    `mixing_floor_limiter_not_confirmed`. The form also refuses a target entity that cannot take
    the circuit's water, and a valve entity that cannot take a position from 0 to 100 %.
  - **Nothing new in the recognition period**; a safety close goes out whenever the drive holds
    the valve. A failed write is tried again at the next step and shown (`drive_failed`); it never
    stops the boiler's control.
  - **The hand-back**, on every exit, and at Home Assistant's stop before the boiler's own: A puts
    back the target found before control, never above the circuit's maximum and inside the
    controller's range (a controller whose lowest is above the maximum gets its lowest where it
    shows a higher target, else nothing); B leaves the valve closed — the floor without heat
    rather than too hot. A drive that holds its entity is stored with the control state, so a
    restart hands back what the last run took; the target found is stored capped at the circuit's
    maximum. A renamed controller or valve entity is followed, in the settings too.
    A hand-back that failed is tried again, as for the boiler. The one exception: the plugin no
    longer drives the valve — its circuit, its entity or control left the settings, the plugin was
    removed or disabled, its setup failed for good, or the settings cannot be read — and the last
    run still held it. Not told: an entity another circuit drives now with control on. Of a
    circuit's two drive fields only the one its drive uses counts. It is not tried again: a
    repair issue for the entity, lasting and fixable, says what to set by hand — the controller's
    temperature before control where it is known, or "close the valve" — and the plugin writes
    there no more. The temperature named is never above the circuit's maximum stored with the
    hold; where that or the temperature cannot be read, as in a record of an earlier version,
    the notice says it is not known. The hold stays stored for as long as the notice exists,
    and each setup tells it again: a notice lost to a crash comes back, an ignored one stays
    ignored. The hold goes when the user confirms the notice, or when a circuit takes the valve
    back, also in a later setup. A notice confirmed while the plugin is disabled comes back once
    at the next setup. It does not hold up the boiler's own hand-back.
  - What the user sees (I28.5): Control state's attribute `mixing_circuits` (each circuit's
    target, mixed water, what its drive last wrote and what the entity shows, the drive's state
    and a safety close's cause), the three alarms, the journal's entries for the target written
    (changes of 1 K or more) and the valve's safety closes, the diagnostics and the AI assistants'
    tools.

### Gateway topology

How the gateway is set up decides what the plugin may do and what hand-back leads to. Other
gateways have similar variants (DIYLess and ESPHome as master or pass-through; EMS-ESP with or
without a controller). F3 found that neither the OTGW's mode nor a connected thermostat can be
read reliably through Home Assistant (the mode is read only when the gateway connects; there is
no presence entity).

| Gateway mode | Thermostat | Who controls the boiler | What the plugin may do | Hand-back leads to |
|---|---|---|---|---|
| monitor | physical | the thermostat; the gateway only listens | monitor only | — |
| gateway | an OpenTherm thermostat | the thermostat; the gateway may override its values | flow setpoint (override `CS`) or, later, the thermostat-like mode (override the thermostat's room temperature and setpoint) | overrides cleared — the thermostat takes over, heating continues |
| gateway | an on/off contact, or "I don't know" | the contact through the gateway | monitor only — control is blocked (decision 1) | — |
| gateway | none | the gateway acts as master | flow setpoint; later the thermostat-like mode (injected with `AA`) if the boiler heats on its own regulation without `CS` | overrides cleared — heating stops |
| monitor | none | nobody | nothing | — |
| — | virtual — a controller on the HA side (e.g. DIYLess or ESPHome as master) | that controller | through its entities: flow setpoint if it exposes one, later the thermostat-like mode's values if it runs its own regulator | the user's chosen method for its entities |
| — | relay (class 3), an optional old thermostat in parallel | the plugin, through the relay | heating on and off only | the declared rest state: "off" — heating stops unless an old thermostat in parallel heats; "on" — the boiler heats on its own dial or thermostat |

- The topology is part of the configuration, declared by the user in the "Boiler interface"
  item (F3: it cannot be read through Home Assistant; I8 D2), which offers only the topologies
  the connection's write path can control through — a controller on Home Assistant's side
  (ESPHome, EMS-ESP) is virtual without asking — and shows itself again with the thermostat
  terminals' question where a gateway topology has them.
- In every topology, after a hand-back or while Home Assistant is down, the water follows the
  boiler's or the wall thermostat's own maximum, not the plugin's circuit maximum: an unmixed
  underfloor loop then rests on that maximum alone, so it is set there too (§5, the safe hand-back).
  The plugin's circuit maximum cuts nothing; the texts of an unmixed floor say so, name EN 1264's
  surface limits — 29 °C, 35 °C at the edges, 33 °C in bathrooms — and a typical floor's supply of
  about 54 °C at that limit (Uponor), and advise a separate temperature limiter on the floor's
  supply, as the makers require (the owner's decision of 2026-11-30; texts only,
  [literature](literature.md)). A floor behind a mixing valve the plugin runs rests then on what
  the hand-back left — its controller's own target and limits (A), or the valve closed (B) — and
  on its own safety limiter, which control requires (I28).
- Both gateway topologies — with a thermostat and stand-alone — ask what is wired to the
  gateway's thermostat terminals: an OpenTherm thermostat, an on/off contact, nothing, or "I
  don't know" (decision 1). Control is blocked for an on/off contact and for "I don't know": the
  gateway keeps a `CH=0` through `CS=0` and the override's lapse, so after a crash while "off" an
  on/off thermostat could not heat the house. The monitor works as before. An answer that
  contradicts the topology — an OpenTherm thermostat with stand-alone, nothing with a thermostat
  — is refused in the form with a hint to pick the other topology. A gateway entry made before
  0.2.2, without this answer, keeps control stopped, with a notice asking for it (answer K).
  "Off" as a low `CS` with `CH` left alone, for such installations, waits for the user at K4
  (decision 11).
- Control modes the topology does not allow are unavailable, with the reason shown.
- Hand-back stops the plugin's heating demand. Without a thermostat heating stops until the plugin
  or the user acts; the config flow states this risk, and after a stand-alone hand-back the
  Control state says that frost protection now rests on the boiler's own, if it has one; the
  alarm "handed back in frost" rises while a room reads below 5 °C, and clears at or above 7 °C
  (S-57; provisional). A lost boiler link is no exception: in every
  gateway topology it raises an alarm and control hands back — stand-alone, heating stops (the
  user's decision, 2026-09-25). A relay is the exception: an alarm, and no hand-back (§5 class
  3). A settings save that keeps control is another (§7): no hand-back, and if the new run does
  not come back within the lapse, a stand-alone gateway stops heating.
- The plugin never changes the gateway mode on its own; the gateway stores its mode
  persistently (F3). The OTGW hand-back is the safe hand-back: `CS` at the lowest water
  temperature, `CH=1`, then `CS=0`.
- **The wall thermostat on a gateway** is not synchronised in 0.2.2. The form's texts say that
  while the plugin controls, the wall thermostat's heating setting and its off switch do
  nothing (its hot-water settings still work), and that after a hand-back or a Home Assistant
  outage it heats by its own setting and program. The plugin shows the temperature the wall
  thermostat would keep after a hand-back, from the optional "wired thermostat setpoint" signal,
  and warns when that value is unknown or below 18 °C, the WHO's lowest indoor temperature in the
  cold season (WHO Housing and health guidelines, 2018; the owner's decision of 2026-11-30). A VT
  zone built on the
  gateway's own thermostat entity is refused: it would call for heat whenever the flame burns.
  Synchronisation, VT leading and off by default, comes in a later release.
- Without a thermostat, an HA outage longer than about a minute stops heating: `CS` lapses
  (F3); the config flow and the Control state say so.
- An emulated OpenTherm thermostat inside the plugin stays for later (§9).

### Topology

Boiler → circuits → zones. One boiler per HA instance, in a single config entry; the data model
covers several circuits from the start.

### Circuits and curves

Underfloor and radiators need different curves. Every circuit has its own curve and limits, and
takes the emitter types of its zones (S-33); the burner is shared.

| Circuit control | Example | What the plugin does |
|---|---|---|
| Unmixed, shared | radiators and underfloor on one loop, no mixing valve | one curve for the loop, capped by the most sensitive emitter (underfloor maximum flow) |
| Controlled through the boiler | ESPHome's second circuit, EMS-ESP's mixing module without a control unit (OpenTherm CH2 on the gateway is refused: its firmware sends 8 °C) | one circuit at most; its own water (main curve, own curve or fixed) as a setpoint written and read back; boiler flow = highest group's water + the excess (on EMS-ESP the plugin adds it; unconfirmed on a real module); handed back alone, the lowest water then the release (§5) |
| Controlled by other automation (mixer, pump) | external mixing controller, a mixer driven by HA, a separate weather controller | heats while its "circuit asks for heat" entity is on or one of its zones asks — an entity that cannot be read asks nothing, and the control state says why; with the limit of open valves on, its request waits for the rooms' valves, unless it asks by its entity and is ticked "Has its own way for the water" (§7); while it asks, keeps the boiler's water at or above its need (an entity's reading first, else the value entered), nothing added — a need is for a load hotter than the curve whatever the weather (a fan heater, a ventilation coil, a tank), not for a floor behind a mixer, which the form warns of once (2026-10-14); never drives the mixer or the pump (I8, decisions F3, F6) — for a mixer the plugin should drive, the last row (I28) |
| Passive fixed | thermostatic mixing valve | declared fixed temperature, which tells its zones what water they get; no lower bound on the boiler's flow — the curve, the valve standing open at or below its setting (2026-10-14, replacing S-42's setting + 5 K) |
| Behind a mixing valve the plugin runs (I28) | underfloor heating behind a motorised mixing valve: a mixing controller that takes a target, or a valve that takes a position | its own target — a fixed temperature or a curve of its own —, never above its maximum; written to the controller (A) or held by the plugin's own loop on the mixed water (B); while it claims the water, the boiler's water is at least its target + 5 K, the highest claim setting it; the valve closed for safety when the mixed water is too hot or its sensor lost; a floor's own safety limiter required (§5, "A circuit behind a mixing valve the plugin runs") |

- The rooms are VT's (I12.11): the thermostats VT hands over and marks "used by the central
  boiler". With one circuit every room is in it; with several, each circuit lists the rooms it
  feeds. Zone arbitration (the critical zone) runs per circuit. A zone fed by two circuits — a radiator on one, a floor loop on the other — is in
  each by its own devices (I8.8b, I8.8c): watched and counted once, its heat available through
  either; in a circuit run by other automation it asks whenever it wants heat — `vtherm_api` does
  not tell which of its devices VT has on (I12.7), so the warmer side stands.
- Anti-cycling and DHW act on the boiler (shared burner); curve tuning and the seasonal tune-up
  act per circuit.
- Condensing depends on the combined return of all circuits.

### Zone algorithms — any

- Core uses VT's data only, through `vtherm_api` (I12.7): the duty cycle and valve opening VT's
  power hook reports, the room temperature against its target, whether a device is on. One
  exception: the rooms' valves and relays are the user's own devices, which VT names in
  `entry_infos`; their state is read from Home Assistant, for the low-flow alarm and, where the
  user chose them, for the limit of open valves (W61, §7) and for the last valves held open (W9, §7).
  There it is read for control: the openings decide whether heating may start, and which valve is
  held. The plugin writes none of these devices, with one exception: a valve it holds open for the
  pump, to which it writes the closing VT asked for (§9). The outdoor sensor VT names is read the same way, for the warning that VT gets
  nothing new from it only, never for control.
- Nothing of SmartPI or Auto-TPI is read, and the plugin pauses no zone's learning (I12.9, the
  user's decision of 2026-11-25: pausing a zone algorithm is the user's). With control set up, one
  binary sensor, **Gives no heat**, is on while a room calls and the boiler gives it no heat —
  VT's central boiler not calling, hot water with priority, a boiler fault, the outdoor cut-off
  holding while VT calls, the limit of open valves holding while a room calls or asks (W61;
  `valves_too_closed`, `small_rooms_wait` where rooms marked as too small to heat alone wait for others
  (W66), and `valves_not_known` for the lock), the least pause after heating
  (W4; `least_pause`, also in its last moments and through VT's delay right after it), or the plugin unable to vouch for heat (handed back, blocked, another
  controller, VT's decision unknown) — with its reason; it is off only while the plugin knows
  that no room calls, whatever the boiler does (a room whose valve is only held open for the pump, W9,
  does not call), and unavailable while control is off; while
  control waits for data, or at a start's blockers alone, it keeps its last value. One more
  reason, `boiler_pause` (W64, the owner's decisions of 2026-12-30): control heats, a room calls,
  and the boiler pauses by itself in a heating call with its pump standing — the burner and the
  pump both known off for a minute, hot water known off, and the pump's signal believed (seen on
  after a burn, the pump's run-on). It is behind one switch for the whole boiler, **Count the
  boiler's own pauses**, off by default (advanced, **Heating**), since in rooms whose SmartPI is
  older than 1.2.1 or has no water sensor the same signal can make rooms colder, and with a buffer
  or a low-loss header the sensor could say something untrue; the plugin does not read SmartPI's
  settings, and no repair is raised for the switch. With it on the sensor has the attribute
  `boiler_pauses`, `waiting_for_pump` or `counted`. Told only: nothing is written to the boiler
  because of it, and nothing in control reads it. VT's
  activation delay is no such time — the sensor is off during it: it is part of every start, and
  SmartPI 1.0 starts no calibration pulse at hours that held a cut on the two days
  before (I21.3, the owner's decision of 2026-12-08). The same holds while only a relay's actuator
  is still opening before a start: the sensor keeps its value. But VT's delay right after a hold of
  the plugin's own, the limit of open valves, the outdoor cut-off or the least pause, belongs to the same gap in
  heat: the sensor then stays on until heat comes (W61). The user picks it in SmartPI 1.0's "heating
  unavailable" input, or uses it in an automation (the user guide gives SmartPI 0.6.x's, to be
  removed on 1.0, and a template of the user's own for monitoring only). SmartPI's "better
  signal" was struck by the user on 2026-10-12 (§9). The user guide recommends SmartPI 1.0's
  "Hot-water heating" with the circuit's flow as its water sensor (I21, the owner's decision of
  2026-12-08): SmartPI then converts its command by the radiator's output at the measured water,
  so the plugin's moves of the water do not read to it as changes in the room.
- Per zone, the plugin judges **heat available** (named "hot water available" before 0.2.2,
  P-61), shown in the diagnostics — the boiler's heat is reaching the zone: yes while the flame burns and the flow
  is clearly above the return (above the room, by a wider margin, only where no return is
  known: a mixed circuit's water goes back through its own mixing, and an installation may map
  no return); no while the flame is out or DHW is active on a boiler where hot water has
  priority; unknown while a mapped flame, the flow or what it is judged against is unknown or
  stale. Without a flame signal the water alone decides (I8, decision C1). The water data for
  zone algorithms built in I9 (the `smart_boiler` attribute on VT's thermostats and the feature
  manager's properties) went with I12.9: nothing read it. No entity of the plugin is a zone's, and a zone is no more
  than its thermostat, its circuit and its emitter type: the
  per-zone entities, the zones' emitter output and exponent, the monitor's "near room
  temperature" (I8.1d) and the emitter power factor (I8.2) were removed
  (`docs/en/development/plans/plan-i8-boiler-forms.md`).
- Hot water counts as heat the rooms miss — **Gives no heat** on, with the reason "hot water" —
  only where it has priority (I6, decision 8), and only while heating is wanted.
- By default the water temperature changes gradually, up and down (ramp, §7). Makers limit only
  the rise of the flow setpoint, against cracking noise in the pipes (Siemens RVL482), load peaks
  after a setback (Danfoss ECL) and the burner's firing rate overreacting (Weil-McLain NURO); no
  maker gives a reason the fall must be immediate. The one maker default found, Siemens
  QAA73.110's, is on and 5 K a minute, for the rise ([literature](literature.md)). The fall too is
  the plugin's choice (the
  owner's decision of 2026-11-30), from its simulation: 1.27 times the boiler's own starts with
  the ramp both ways against 1.46 times upward only (comfort correction on, daily swing at
  −5 °C; measured with the 30-s hold on VT's "off" of I12.23, before I17.1's 2 minutes).

### The thermostat-like mode (later)

Decided by the user on 2026-10-10 (`docs/en/development/plans/plan-i8-boiler-forms.md` G; sources:
`research/2026-10-10-room-values-mode-sources.md`). Hidden in the options until it works: an
entry that chose "room temperature only" before reads as monitoring only (I8.4a, minor version
14), which is what it did.

- Heating on and off follow VT's decision, as in the other modes; never a comparison of
  temperatures.
- Only zones asking for heat now count. The one that lacks most wins; its target is the highest
  known — the VT setpoint, or SmartPI's published setpoint. The zone changes only on a clear difference, and at once when it stops asking.
- While a zone asks, the boiler sees at least a minimum deficit — its own regulation never stops
  heating a room VT still heats (provisional value).
- Two kinds, the user's choice by the device: "temperature and setpoint" (two entities, or
  OpenTherm ID 24 / 16 through built-in support) or "difference" (one entity).
- Rounding to 0.1 °C or the target entity's step: the deficit up, the temperature down, the
  setpoint their sum — never no deficit while a zone asks.
- Safeguards: within plausible room bounds; sent on a change only and not too often; cleared —
  never frozen at the last value — without a valid zone, and on hand-back. Only a boiler with
  room influence enabled acts on these values, and then it changes its flow temperature with
  them — which is why they are guarded. What ESPHome OpenTherm and EMS-ESP take is checked before
  it is planned.

## 6. Data and its sources

| Group | Examples |
|---|---|
| Boiler specification | connection, heat source, type (single-function with or without a hot-water tank, combi, combi with a tank), hot-water priority, min/max power, modulation range, max CH setpoint, condensing, water-pressure limits, gas consumption min/max |
| Boiler settings (installer menu; later, §9 — S-60) | CH hysteresis, anti-cycle time, pump overrun, summer threshold, built-in curve |
| Installation | circuits, circuit type (I8 F2: "controlled by other automation" was "mixed by a separate controller"), curve per circuit, emitter types, each circuit's highest water temperature (the curve's former maximum merged in), mixing valve, bypass |
| Building (whole house, in kW; for statistics — I8 E2) | heat loss and heating threshold, measured only since I14.11: nothing is entered (for statistics: it switches no heating) |

- Every parameter has a source and a confidence, and its source is shown: class default →
  user-entered → measured → learned. The user's entry always wins over measured and learned
  values; learning ("apply", later) moves only within the band around it (principle 13, S-58). A
  mismatch between declared and measured values is a diagnostic finding.
- A field shows only where it can work, and a value already set stays when its field is hidden
  (I8 A3, E1, E4): the boiler's maximum power and modulation meaning with a modulation signal;
  its gas per hour at minimum and maximum power (m³/h, kg/h for LPG, from the manual's technical
  data) with it and without a gas meter; the pressure limits with a pressure sensor; the bypass
  with a pump or heating-active signal; the highest heating setpoint but for a relay; the
  flue-gas limits for a condensing boiler with a flue-gas sensor — the monitor's other judgements
  have their values in the code (I14.14). A stored value the options cannot take is shown, to be
  fixed.
- Regular users answer what their installation needs; power users can fill every field (§4).
  Manual entry always wins; boiler data read from the integration only suggests and waits for
  confirmation.
- The building's heat loss and heating threshold are measured only (I14.11, the owner's note 8):
  recorded heating days measure them; until they count, the diagnosis's load check says the
  load is unknown and the degree-days use the default threshold (15 °C). The design load, the
  design outdoor temperature and the threshold entered went with the Building section in
  I14.11; floor area, insulation and thermal mass in I8 B5. An estimate from gas bills comes
  later.
- From the third heating day the monitor also shows an early heat loss, and where the days point
  for the threshold, each with its accuracy and how far the measuring has got (the source
  `early`). They are shown only: control reads neither building value, and the diagnosis, the
  degree-days, the estimate from power and the outdoor cut-off's hint wait for a value that
  counts. A reset of a measured value can be undone for up to a year; administrators and
  automations only may reset or undo, and the journal records each.
- The building model is the whole house in kW — the boiler's load. It does not duplicate the
  zone algorithms' room models.
- The boiler's signals are picked on one step (I8 D3–D7), control's read-backs among them: the
  setpoint the boiler received is the "CH setpoint" signal, required for control of the water
  temperature, and heating on/off as the boiler gets it a field of its own, asked only there;
  the control step no longer asks them. A relay asks first "Do you also read
  the boiler through another integration?" — No by default, Yes where such a signal is already
  mapped: No offers what a relay installation reads — flame, flow, return, the boiler's electric
  power, the gas meter, the outdoor sensor and the weather — and the other boiler signals mapped
  before go at the save; Yes offers every signal. The outdoor temperature comes from any outdoor
  sensor (the boiler's own, a weather station's or another). The setpoint and the room
  temperature of a thermostat connected to the boiler or its interface are recorded for the
  assessment, for every connection but a relay read through nothing else. An age limit belongs
  to a mapped signal only and goes with it; on a relay the limits judge the monitor and, in
  control, the flame for the holds and the outdoor temperature for the cut-off — control
  switches the relay by the relay's own state.

## 7. Features by stage

This table says in which release each stage stands today; the releases are in the README's
"Roadmap" and in `docs/en/development/plans/plan-0.3.md`, "Releases after 0.2.5".

| Stage | Release |
|---|---|
| Monitor | 0.2 (released); 0.5 adds every signal the boiler gives, shown and judged; 0.6 adds where the starts come from |
| Advisor | later, in an order set when planned |
| Curve (strategy A) | 0.2 (released) |
| Anti-cycling | 0.4 adds the limit of open valves (W61, §7) and the least pause after heating (W4, §7), each with fixed numbers the user sets, off by default (the owner, 2026-12-28; the least burn planned with them was dropped on 2027-01-01, §11); 0.6 counts what the rest would have saved and observes only; acting on that comes once the owner has decided |
| Curve tuning (strategy B) | later, in an order set when planned (learning on the water side) |
| Forecast | later, after the learning on the water side |
| DHW | 0.2 (released); example automations for "heat hot water now" came in 0.2.5 |

What each stage delivers:

| Stage | Delivers | Controls the boiler |
|---|---|---|
| **Monitor** | starts per hour, burn time, condensing share, gas per degree-day, connection state; alarms — information, with a hand-back reaction only where decision 7 allows one (§7); **early warning** (flue gas, ignitions, pressure, hysteresis); **a long burn without warming** — the flame on for 3 h (6 h for an underfloor room) with the rooms not rising: the water too cool for the rooms short, the boiler at its power limit (a warning), the water too hot (`docs/en/development/plans/plan-g11-comfort.md` E); **report explaining changes** (weather / DHW / settings); outdoor sensor check; DHW detection; **forecast recording** (FC0); **signal check** — which optional signals are present and fresh | no |
| **Advisor** | curve and anti-cycling suggestions with rationale and an "apply" button | no |
| **Curve (strategy A)** | the water temperature beside VT's on/off, in place of user automations; curve per circuit; effective outdoor temperature; ramp; keep-alive; the "gives no heat" sensor for zone algorithms (under control only) | yes |
| **Anti-cycling** (to be decided against principles 12 and 14, decision 13) | duty cycling at low load, starts-per-hour budget; planning from the forecast (FC2: mild hours ahead → long cycles from the start) is parked and has no release | yes |
| **Curve tuning (strategy B)** | tuning band Low / Medium / High / Custom (3 / 8 / 15 % defaults); manual / semi-automatic / automatic; **seasonal tune-up** — a little lower each day while rooms hold comfort; per circuit | yes |
| **Forecast** | **anticipation for slow emitters** — raise water earlier before frost, lower it earlier before a warm or sunny day (FC3); lead time learned per circuit | yes |
| **DHW** (optional) | shown as the boiler does it; "heat hot water now" as a request the user's automations act on (I22); no schedule | yes |

**Across all stages**

- **Water-side learning:** from HA history when it covers a heating season, then live; bounded
  change per day.
- **Foreign heat** (a fireplace, a stove, an electric heater) is VT's and SmartPI's to handle:
  the plugin does not detect it (I8.1c, the user's decision of 2026-10-10). A room it warms does not ask for heat.
- **DHW** is detected in every stage; under control, with priority, it turns "gives no heat" on
  while heating is wanted (§5).
- **The Smart Boiler page** (I10, `docs/en/development/plans/plan-i10-boiler-page.md`) shows what
  the plugin knows and decides, in every stage, and nothing it does not: the overview (status and
  the Control state with a way to the settings, tiles, the installation's schematic with the
  circuits taking heat, the curve with "where we are", the last 24 h replayable), Burner, Use,
  Analyses (in three sub-tabs: the burner's starts day by day and by hour, the energy signature, and
  the interface's restarts with the boiler's failed ignitions and flame losses), Journal (what the plugin decided and why, 14
  days) and Status and alarms; the overview's parts are also cards. Every law it shows is the
  plugin's own, sent to it — the page keeps no copy. Changes from it (the numbers that tune control
  — the curve's slope and shift, and at the advanced level the ramp and the decision interval, which
  no settings form asks (I14.12, the owner's decisions 1 and 8) —, forgetting a measured building
  value) go through the plugin's own settings and buttons, an administrator only, after confirming;
  each number has one control and a short text on what it does and what it risks, and the slope and
  shift are drawn on the curve before saving. The settings keep the installation's facts and the
  limits that protect it. VT's two thresholds, picked in the settings, are shown on a tile and
  changed there through Home Assistant's own `number.set_value`; the plugin never reads them.
  Control is switched in the settings, where the page leads an administrator (I11). Where VT's own
  VTherm Dashboard is installed, the plugin shows there too, with nothing to set up
  (`docs/en/development/plans/plan-vd-vtherm-dashboard.md`): the alarms and warnings, the boiler now
  beside the installation's drawing, the heating curve (only where control sets the water) and the
  last 24 h on its Overview, the page's views and the settings in a tab of its own, and a widget on
  each VT thermostat. The widgets only show; the pages and the settings save as the page and the settings window do, through the same checks.
- **AI assistants (MCP)** (`docs/en/development/plans/plan-m-mcp.md`): nine tools in Home
  Assistant's **Assist** set — the boiler's status, the alarms, the journal, the burner and the
  diagnosis, the tab Analyses' figures, the heating curve, the rooms as the boiler sees them, hot
  water, and the settings in force (I22.20; an entity named only where it is exposed, the MQTT top topic and node never by
  their values) — for Home
  Assistant's MCP server or a conversation agent with a language model. They only read: none
  changes the boiler, control, a setting or hot water. They are offered while one of the plugin's
  entities is exposed to voice assistants; the rooms' tool tells only rooms whose VT thermostat
  is exposed. What a tool answers goes to the AI provider the user chose.
- **Hot water** is the boiler's own (I14.20, the owner's decision of 2026-11-30): the boiler
  heats it by its own setpoint and switch-on difference. The plugin never writes to hot water:
  "heat hot water now" is a request (below); it never writes hot water's setpoint or on/off, and
  there is no schedule. Where the boiler heats hot water, the user
  may pick, each optional, the hot-water temperature (OpenTherm ID 26), the setpoint as the boiler
  confirms it (ID 56), hot water enabled by the master, and the boiler's switch-on difference,
  which no OpenTherm ID carries (EMS-ESP's "hysteresis on"); and the user's own controls: the
  entity that changes the setpoint (a number, an input number, a water heater or a climate, never
  one of VT's) and hot water's on/off (a switch, a select or an input boolean). The page's
  hot-water tile shows the temperature, the confirmed setpoint, the boiler's band, whether it
  heats hot water now, the last charge and today's — for a tank with priority, the time the
  rooms stood still —, and without the switch-on difference the one the last charges show (their
  median, about, from three charges on, a tank only). It says plainly when hot water is off at
  the boiler or gateway, without a repair issue: people switch it off on purpose. An
  administrator uses the user's own controls from the page through Home Assistant's own actions,
  within the entity's own bounds, as a dashboard card would; after a change the tile waits for
  the boiler's confirmed setpoint, and says "not confirmed by the boiler" after two minutes.
  Where the setpoint's form is not shown, the tile says why: no entity picked, the entity
  unavailable, or no range from it.
- **"Heat hot water now" as a request** (I22, the owner's decisions of 2026-12-08). OpenTherm
  has no "charge now", and each boiler interface does it its own way; a gateway keeps every write
  in memory that wears. So a press only asks: the plugin's binary sensor "Hot water: heat-now
  request" turns on, and the user's own automation acts on it — a setpoint raised through the
  user's entity (the user guide's examples per interface), an interface's own command where it
  truly charges on call, a script. A press — the page's tile, the
  plugin's button or the action `vtherm_smart_boiler.heat_hot_water_now`, which takes no field;
  a person needs an administrator — is refused, with its reason, where the boiler type heats no
  hot water, a request is on, or the boiler already charges ("hot water active" on, within its
  2-hour rule). The plugin clears the request itself, so it never stays on: when "hot water
  active" turns on (the charge started), or after 5 minutes (no charge where the signal reads off,
  not known without one), counted on Home Assistant's monotonic clock; a stop ends it as cut short,
  and after a restart it comes back off. Every end fires an event once, also the end a start
  finds after a crash, so the user's put-back needs one trigger (I25.1). The tile shows "asked
  at", "charging since", "no charge within 5 minutes" or the refusal's reason; the journal notes each request and its outcome. The
  plugin writes nothing to the boiler for it. The built-in run of I14.21 (0.2.3-beta.3 to
  0.2.3-beta.6), which raised the setpoint by the switch-on difference + 1 K through the user's
  entity and put it back, is gone, and so is the user's "heat now" script or button field
  (decisions 2 and 3): the first start of the new version writes once a setpoint the old run's
  store still owes, checked against the confirmed setpoint, and a repair names the value where
  that fails.

**Control base — from the first control release**

**Missing data** (the user's rule of 2026-09-26/27). Most installations give only some of the
inputs; every feature works with what it has.

- A feature whose input is missing, unknown or unavailable is shown as inactive, and names what
  it lacks in a translated text.
- Missing data never switches heating off by itself, and never blocks the boiler by itself —
  except the boiler link's own data, with no write while they are not fresh (principle 12,
  exception 5). The outdoor cut-off keeps the rule: with no live outdoor reading past the curve's
  hour, or from a source silent for 6 hours, it lets go and heating follows VT (exception 6). The
  limit of open valves breaks the rule on purpose, and only where the user switched it on: a valve
  that cannot be read counts as shut, and its lock holds heating off for as long as that lasts
  (exception 8). A least pause stored and unusable is no such case: it turns the pause off, and
  control runs (exception 9).
- A setting the form requires before control may start can keep control unavailable: the
  thermostat terminals (decision 1), a usable heating switch (decision 11), the relay's "separate
  contact" tick (answer G), and, for a gateway entry made before 0.2.2, the answer on its
  thermostat terminals (answer K: control stays stopped, with a notice asking for it). The
  monitor then runs and the boiler stays with its own control or thermostat — that is not heating
  switched off by missing data.
- When an input goes missing while the plugin controls, the feature that uses it becomes
  inactive, and control goes on with what remains; for example, a room whose thermometer is
  unavailable no longer judges the curve, while its call still counts.
- One entity mapped to two signals: the first signal keeps it and the later one is dropped
  (inactive and named); control gets a blocker and the form refuses it — never an error that
  stops the entry, so the monitor and an owed hand-back go on.
- Three stated exceptions of principle 12 stop heating on missing data: the lost boiler link (a
  hand-back after 5 min, which stops heating stand-alone; a relay gets an alarm and no hand-back);
  every VT zone still unknown after the grace period, or VT's decision unknown (its helper
  neither on nor off), with no working thermostat (below); and, only where the user switched the
  limit of open valves on, its lock.
- An installation that gives no confirmation at all — neither the boiler's signals nor a relay's
  own reported state — gets only the monitor. The exception is a relay that reports no state of
  its own: it is controlled with blind repeats and shown as "controlled without confirmation".

How control decides (principle 12):

- Heating goes on and off with VT's decision at every control step (10 s), and at once when the
  helper changes: on at once, off once VT's "off" has lasted the hold (I12.23, I17.1, I26.2;
  below). While VT's "off" is held, the control state shows the reason `vt_off_held`, not `demand`:
  VT no longer asks, the plugin holds (W46). The length stays in `vt_off_hold_s`. The reason names
  the hold; it does not decide what is written. The decision interval (an option, default 5 min)
  applies only to the water temperature.
- **The holds light no burner where the flame is known** (I26.1, the owner's decision of
  2026-12-09): VT's "off" is held, and VT's activation delay held through, only while heat
  flows — the flame burning without hot water (S-24). The flame off, or hot water on, at VT's
  "off" or at the step VT's wait is seen: nothing is held, VT's decision applies at once. The
  flame going out, or hot water starting, during a hold ends it at that step. The flame not known (no signal picked,
  unavailable, stale past its age limit): both holds work by time — VT's "off" for the hold in
  force (120 s by default), the hold through VT's delay for VT's delay and 30 s, at most 630 s —,
  and only the relay path goes on then, so on a relay a hold may light the burner again
  (principle 12). The same after the command the recognition period keeps. Where the flame is
  known, a hold only lets a running burn go on.
- **The hold's length from the installation's data** (I26.2, the owner's decision of
  2026-12-09; values provisional). Samples: each VT "off" (the helper on → off) of the last
  7 days at which heat flowed; its return is the helper's next "on" less VT's activation delay as
  configured (0 where it has none), not below 0 — when the rooms called again. A return within
  180 s counts; a later one, or none, is a true stop. An "off" with the helper, the flame or hot
  water not known is no sample. Fewer than 20 samples, or VT's delay not known (the returns
  cannot then be told from VT's own wait): the default, 120 s. Returns in at least 1 in 3 of
  the samples: the 80th percentile of the returns, rounded up to 10 s, within 30–180 s. Fewer:
  no hold (0 s) where VT has an activation delay, 30 s where it has none. Worked out at the start and once a day; it moves at most
  30 s a day toward the new value, from the default at first. Shown on Control state
  (`vt_off_hold_s`; `vt_off_hold_source`: `default`, `learned`, `minimum`, `none`), in the diagnostics
  (the samples, the returns and their share), by the AI assistants' **Settings** tool among the
  values the plugin works out, and in the journal when it changes. An "off" the plugin made itself
  by holding heating back (the limit of open valves, the outdoor cut-off, the least pause) is no sample: one within
  10 s after a hold began is the plugin's own. Where a hold begins after an "off" of VT's and keeps
  wanted heat back, its beginning counts as the return only after at least 30 s in which the plugin
  neither heated nor held wanted heat; a hold that begins as the burn ends is none (W61). The hold through VT's
  activation delay keeps its own bound (below).
- **Through VT's activation delay** (I23, the owner's decision of 2026-12-08): where the last
  step heated — the heating decision's "on", VT's "off" held, or the command the recognition
  period keeps after a start — and VT's event says it waits its delay, its helper off, heating
  goes on until VT turns the helper on: at most VT's delay as configured (read from VT's
  settings, at most VT's own 600 s) and 30 s from VT's announcement (provisional). The hold
  of VT's "off" ends only into this one, never into an "off" while VT already waits: a gap at a
  cycle's boundary — VT's "off" with no room calling, then its wait once the rooms call again —
  has no step where the burner could stop. Once it is over, VT's "off" applies with its usual
  hold, counted from when the "off" began. At the end of the recognition period after a start,
  the "heat" it kept counts as VT's "on": VT's "off" then is held for the hold from the period's end,
  into VT's wait if VT announces it meanwhile (the owner's decision of 2026-12-08); not at the end
  of one VT's reload began. Nothing is held against "Stopped", the boiler's own
  fault, the outdoor cut-off, the limit of open valves, the least pause (each ends this hold and
  that of VT's "off" at once), control switched off, a hand-back, VT's decision unknown, or VT's delay while the
  plugin was not heating (the valves open first); with VT's delay 0 or not known nothing is
  held. The control state shows the reason `activation_delay_held` (never beside `vt_off_held`),
  **Heat call** stays on and
  the journal says so.
- **VT decides whether to heat** (I12, the user's decision of 2026-11-25). VT's central boiler,
  set up in VT with its own thresholds (devices calling, total power) and activation delay,
  switches a helper (an `input_boolean`) the user creates and picks in the plugin; the plugin
  follows the helper's state and VT's central boiler event. Control is blocked without the
  helper, while VT's central boiler is not set up (ticked, with both commands), and while its
  commands switch anything but the helper — two controllers would drive the boiler; a repair
  issue names what they switch, and the relay path as the way out. The plugin counts the rooms
  that call, for display and for the heat call's reason "rooms call, VT's central boiler does
  not": a room calls while VT says one of its devices is active; where VT gives no device state,
  by VT's own rule — a valve open at all, or without a valve a duty cycle above 0; a room whose
  valve VT regulates, only with a share above 0 (§5, "Who calls"). A helper that is off by the
  plugin's own "no heat" (below) is never told as "VT's central boiler does not": the reason is then
  the plugin's hold. Its own demand
  — the count, devices, power and opening thresholds, with their checks and the alarm "a demand
  criterion has no data" — went at I12.8; an entry that had set any of them gets a repair notice
  listing the values, to set in VT.
- A room counts only while its state is known: a thermostat VT has not handed to the plugin, or
  has not started — before VT's first `refresh_state` on the plugin's manager — is unknown, also
  after the recognition period, never "no demand" (decision 1 of
  `docs/en/development/plans/plan-0.2.3.md`). A started room whose mode is "off" does not call
  (S-34). Power shedding turns its devices off, so it does not call. A room in "auto" or
  heat_cool calls only while its action says so; with its action not known, by its valve or duty.
- **The recognition period** (decision 3): after Home Assistant starts or VT reloads, until every
  room has reported — VT has started its thermostat and handed it over — at most 10 min; until
  then the rooms are those the plugin knew (its rooms' store). No new decision is taken
  meanwhile, but for two that turn a kept "heat" off to the period's end: the boiler's own fault,
  and the limit of open valves, where it is on, once it holds (below). If the plugin controlled the boiler before the restart — a clean restart that handed
  it back included — its last command is kept, or restored at once, with its keep-alives, where
  the stored wish is "control on", no latch or internal error holds, the control options equal
  those the control was taken with, and no other blocker holds; until the write target and the
  boiler link are available nothing is written and the restore waits, and a link not yet
  reported never turns the restore into a hand-back. When a condition fails, the owed hand-back
  goes first; where control did not hold the boiler, the plugin waits. A lost or damaged store:
  the plugin assumes it was controlling and hands back first (answer K).
- **The grace period:** a room that becomes unknown while VT runs keeps its last answer for
  10 min; then it drops out and the known rooms decide (this changes N3 of 2026-09-25). A room
  still unknown when the recognition period ends has no last answer and drops out at once. A
  room's temperature judges the curve — the long burn and the critical zone — only while it is
  trusted (I12, decision 8): not while VT runs it in its
  safety mode (VT's safety event), while its thermometer, as VT's settings name it, is
  unavailable or unknown, or before VT has measured it since the plugin started. Its call still
  counts as VT shows it; **Control state** lists it, and no alarm rises (the alarm on a zone
  unknown or without its sensor, S-35, went at I12.10). An implausible room temperature is
  unknown; one plausibility rule serves every room reading, −30 to 45 °C (S-06; provisional).
- **Every room unknown** after that, or VT's decision unknown (its helper neither on nor off):
  nothing asks for heat (decision 3). With a **working thermostat** the boiler is handed back to
  it, or to its own control. A working thermostat is a gateway with an OpenTherm thermostat
  declared on its terminals; the entity path with the tick "the boiler has its own room
  controller" (for example an EMS room controller on the bus); or the relay path with that tick
  and the rest state "on" (the relay is the boiler's heat-demand contact). Nothing else counts:
  not a relay resting "on" without the tick, not the tick with the rest state "off", not a
  hand-back value declared "the device's own control resumes" without the tick. The tick is not
  offered on a gateway (answers F, M). Without a working thermostat the plugin does not heat —
  its usual "off", for a relay the relay off, never its rest state — with no hand-back; a circuit
  run by other automation that asks still heats (principle 12's seventh exception). Either
  way an alarm — "no zone known", or "VT's decision unknown" — and a repair issue rise, with the
  monitor only too — an error where heating stops, a warning after a hand-back or with the
  monitor only — and control resumes by itself when a room or the helper answers again (after a
  hand-back: provisional). This replaces "heat on the curve when no zone is known", whatever
  the outdoor temperature.
- VT's central mode (Auto, Stopped, Heat only, Cool only, Frost protection) acts through VT: VT
  applies it to the thermostats that follow it, and its central boiler decides on what they ask.
  "Stopped" is not a hand-back (the user's decision, 2026-09-25): control goes on, and with
  nothing calling VT keeps the helper off, so heating stays off — nothing heats against frost
  then, as frost protection is VT's (I12.10). The plugin does not read VT's central mode itself;
  it reads each room's reason for being off through `vtherm_api`, and where VT holds every room
  off by its central mode ("Stopped"), it follows VT's "off" at once, without the hold meant
  for VT's cycles' boundaries (the owner's decision of 2026-12-07).
- Summer and winter come from VT. With VT's zones off nothing calls, and the boiler does not
  heat. On top of it, the outdoor cut-off holds central heating off above an outdoor temperature
  (principle 12, exception 6; the owner's decisions of 2026-12-18): a switch on the current
  outdoor value within a day, not a seasonal switch from a forecast (FC1, §9, stays struck). The
  monitor keeps the building's heating threshold, for its degree-days.
- **The outdoor cut-off** (W33). The option is in "Control mode" at both levels of detail, hidden
  in monitoring only; on by default at 20 °C with a band of 1 K. Threshold 10–30 °C in steps of
  0.5; band 0.5–3 K; the point of return, threshold less band, never below 9 °C. It compares the
  curve's effective outdoor value (the lower of the current reading and its mean). While it
  holds, VT's call — frost calls too — gives no heat: control writes what VT's "off" writes, hot
  water is not touched, and a circuit run by other automation still heats. Holding starts above
  the threshold and ends at or below the threshold less the band; in between the state stays.
  Missing data: a lost sensor keeps the last value for the curve's hour, then the cut-off lets
  go, or the weather entity decides where one is picked (at once while control keeps the sensor
  left out as stuck or reading too warm, also after a restart); a source that is available but
  reports nothing for 6 hours is let go; no live reading at all means no hold, never the day's
  mean. A stored value that cannot be used turns the cut-off off, control runs, and a repair issue
  names it. The cut-off stores nothing of its own: after a restart it holds again once the
  recognition period ends. The finding that a sensor is left out is control's, stored with its
  state. It shows as the status `outdoor_cutoff` (`off`, `holding`, `below`, `no_live_reading`,
  `invalid`) with its time, threshold and band, as a binary sensor "Outdoor cut-off", in the journal
  (start and end) and on the page. The monitor's analyses of stops, starts and breaks leave out its
  spans, and the building's heat-loss fit leaves out whole days it held while VT called. VT's
  Auto-TPI learns nothing while VT's central boiler is off. From VT 14 the plugin tells VT that it
  holds heating off, so that boiler goes off and nothing is learned from cycles with no heat (W61,
  below); once the cut-off lets go, VT waits its activation delay anew. An older VT cannot be told:
  its boiler stays on under the cut-off, and Auto-TPI may learn from such cycles; the user guide
  says so.
- **The limit of open valves** (W61, the owner's yes of 2027-01-01; principle 12, exception 8). The
  option "Start only with enough valves open" is in "Control mode" at both levels of detail, hidden
  in monitoring only. It is a choice of two: "No, alarm only", set at first, leaves heating alone and
  only the low-flow alarm tells of water with no way; "Yes, hold heating and alarm" switches this
  limit on beside it. The warning comes with either answer, where its signals allow it, and the form
  says where it cannot come. The choice is shown only where VT asks plugins about its boiler (from
  VT 14); with an older VT the warning works alone. A limit already stored stays shown and goes on
  acting, so an older VT put back does not take the protection away. Choosing it is refused where no room can tell an opening, and where VT has
  not handed its rooms over yet, as in a first setup. It acts alike
  on the water path and on a relay, and only while the plugin controls the boiler.
  - *The sum.* Each valve counts at its own opening, in percent: two valves at 20 % are 40. A valve
    at or below 5 %, or at or below the position VT leaves it at when closed, counts 0. A device two
    rooms name counts once. A relay counts 100 once it has been on for the opening time of its
    actuator, and 0 at once when it goes off. That time is the longer of the plugin's own field and
    VT's activation delay for the boiler, at most 5 minutes of it. A valve that cannot be
    read counts 0 at once. Behind a mixing valve the plugin runs, the rooms count 0 while that valve
    is closed for safety, and count for a start where one of them calls.
  - *Start and stop.* Heating starts only with the sum at the start number or above, also after a
    stop with a sum between the two numbers. Once it runs it goes on down to the stop number, the
    boiler's own relights included; below it for the whole wait, heating goes off. The start number
    must be at least 10 above the stop number.
  - *Every valve shut.* Where every device is read and every one has been shut for 3 minutes without a
    break, heating goes off then, also where the set wait is longer: so the hold never comes later
    than the warning. A relay that is on, or a valve held open for the pump, is a way. Where a device
    cannot be read, where a room names none or never tells its opening, and with a bypass or low-loss
    header ticked, the set wait alone counts.
  - *A relay still opening.* Where only an actuator's opening time is missing, this is an ordinary
    start, no hold: the reason is `valves_opening`, and that time runs together with VT's delay.
  - *A circuit run by other automation* that asks by its entity may be ticked "Has its own way for
    the water": its request then passes the limit, for a tank whose valve is open while it asks. An
    optional entity, "Its way is open", lets it pass only while that is on or open. An entity that
    cannot be read locks heating as an unread valve does, and the alarm names the circuit. Without
    the tick a tank stays cold while the rooms' valves are shut, all summer; with a wrong tick the
    boiler heats against a shut valve. A circuit that asks only through its rooms waits with them.
  - *After a start.* What is not read yet counts 0, so nothing new starts on it. A "heat" kept from
    before goes on, and its wait begins once every device was read, at the latest after 10 minutes.
    While VT reloads, the devices it named last go on being read. A burn kept for a circuit with its
    own way (a tank) is no burn for the rooms: it goes on while that circuit asks, and, while its
    request cannot be read yet, for 10 minutes at most. Behind a mixing valve the plugin runs, where
    VT tells none of the circuit's rooms, the circuit's way counts as open for 10 minutes only, then
    as shut: a room with a dead device is never started, and would else keep the boiler on for ever.
  - *Rooms too small to heat alone* (W66). The user's list, empty at first, offered with the hold. It
    holds rooms that tell an opening and are not outside the boiler on purpose; the form refuses a
    list that leaves no other such room.
    - *The cap.* The openings of the marked rooms together count at most as much as those of the other
      rooms together, and the whole sum is 0 while a marked room is open and none of the others is. A
      radiator outside the boiler on purpose adds its opening as before, but is no room to wait for; one
      device that a marked and an unmarked room name counts as the unmarked one's. It holds for the start
      and in a burn. With the start at 50 and the stop at 25 the other rooms need 25 to start and 12.5 to
      go on. With only marked rooms open nothing starts, and a burn goes on for the wait, then stops. An
      open valve of a marked room is a way for the water, so the 3 minutes of "every valve shut" do not run.
    - *The reason.* `small_rooms_wait`, where it is the marks alone that keep heating off: with every relay
      that is on counted in full, the sum would reach the start number without them, and does not with
      them. Else it is `valves_too_closed`. The lock stands only where it would stand with no mark.
    - *When no mark counts.* Where no unmarked room is left that tells an opening (one VT has not
      started, or that is disabled in VT, counts as left only for 10 minutes after the plugin's start);
      and where the cause of
      the lock stands in the rest of the house: an unmarked room asks and its opening cannot be read or is
      never told, or a circuit's way cannot be read. An open relay of a marked room then still lets the
      house heat.
    - *Near freezing* (W67; `core/near_freezing.py`). The tab "Rooms and limits", right after "Control
      mode" in both flows, shown where control is offered and the hold is stored, holds two lists of
      ticks, one for each room by its name: the rooms too small to heat alone (none at first), and
      "Ignore the limits below 7 °C", **all rooms at first**; what is stored is the rooms left
      unticked (`valve_guard_frost_kept`), so a room VT hands over later lifts the limits. A room is
      near freezing from a reading below 7 °C until one of 9 °C or more, equal being equal. Only a real
      reading says either: fresh, from −30 to 45 °C and trusted, or measured by VT less than an hour
      ago. With none, what was known stays for an hour, then the room is not near freezing: a
      thermometer that is gone never takes the limits away for long. One that hangs with an old value
      is believed as long as VT believes it.
      A room lifts the limits while it is near freezing, asks for heat, is not outside the boiler on
      purpose, is not on the list of those that keep them, and its own way is not surely shut: its
      water passes (a mixing valve closed for safety gives none), and one of its valves is open above
      5 %, or it cannot be read, or a relay of it is on and still opening. One room is enough. While
      it lifts, no mark counts, nothing locks, a burn goes on with neither wait, and before a start
      the state is `free` or `opening`. It ends at once as the last room is done: a burn is then not
      cut, the sum below the stop holds it after the wait. The lock's alarm ends with the lock, also
      where VT does not call. It only lets a call through, and never starts heating: VT's or Zone
      Boiler Demand's call is still needed, and the plugin gives no protection from freezing. What
      stays: the least pause, the outdoor cut-off, VT's "Stopped", the boiler's fault, a mixing valve
      closed for safety, the low-flow alarm and the repairs of a valve that cannot be read. With every
      valve surely shut the boiler does not start. The 7 °C are VT's default frost preset; a room kept
      there never reaches 9 °C and lifts the limits at each call, so it is to be unticked. Nothing is
      stored of the watch: it lives in memory only. The page's card "Open valves", the attribute
      `limits_lifted_by` of "Heating held", the diagnostics and the assistants' tools tell it.
    - *What stays as it is.* The low-flow alarm, the valves held open for the pump (W9), and what is
      written to the boiler.
    - *Stored values.* A list that cannot be used marks nothing, an entry that is no entity ID is left out,
      and the log says so: the limit itself goes on.
  - *The order.* The boiler's own fault comes first, then the least pause (below), a circuit with its
    own way, the limit, the outdoor cut-off, and VT's decision last, which counts as "off" where only
    held valves call (W9, below). Where two hold, the upper one's reason is shown, and heating comes back once neither holds. A hold is the reason shown only where
    heat is wanted; the lock is always named.
  - *What tells it.* **Control state** and **Heat call** with the reasons `valves_too_closed`,
    `small_rooms_wait` (marked rooms wait for others), `valves_not_known` (the lock) and `valves_opening`; "Gives no heat" (§5); the binary sensor
    "Heating held" (below); the alarm "Heating locked: a valve cannot be read" with its repair and
    the event `vtherm_smart_boiler_valve_lock` at its start and its end (`type` `start` or `end`, the
    rooms, valves and circuits, the sum and the limit); a warning for a valve or relay not readable
    for 10 minutes, and one for rooms that waited an hour, never a marked one, near freezing neither; the page's card "Open valves", the journal
    (a hold's start, a change of its cause, its end) and the AI assistants' tools. The sum is shown
    rounded down, so it never reads as enough while heating waits. Where marked rooms wait for others,
    the page and the journal give no figures, as "together 0 %" beside an open relay would puzzle; the
    journal tells that hold after 30 minutes, not 2; and no warning comes for a marked room's long
    wait, as the plugin steers the boiler, not the rooms' heat. Where too few valves are open without the marks too, or in the lock, the sum shown
    counts the marked rooms in full, so that an open valve never stands beside "0 %"; control acts on
    the capped sum. For a marked room the page says that it starts the boiler "only with others (your
    mark)", and the notice that a room can never start the boiler alone is not given: it is what the
    user asked for. A start after a marked room's wait is told by what began it, not as the limit
    letting go.
  - *Rooms whose heads never tell an opening* (a plain thermostat head): such a room calling alone is
    always locked. The form names these rooms, and the repair has words of its own for them.
  - *Where going back to the alarm only does not help:* a valve VT itself regulates. VT does not call for it while
    it cannot read it, whatever the plugin does. The repair says so.
- **"Heating held"** (W61): a binary sensor for whoever wants to know why the plugin holds heat back,
  the user's automations and any other plugin alike (the owner, 2027-01-01: one general way, not one
  made for Zone Boiler Demand). It is there wherever control is set up, off where no hold is switched
  on. Its codes, like those of **Heat call** and **Gives no heat**, are an interface: none is renamed or
  given another meaning, new ones may come. `vtherm_api` has no place for a reason: VT hears only
  "no". It is on while the
  plugin itself would keep the rooms' heat back were VT to call, whether or not VT calls now; so in a
  warm house with shut valves it is usually on. `reason` is `valves_too_closed`, `small_rooms_wait`,
  `valves_not_known`, `least_pause`, `outdoor_cutoff` or `only_held_valves` (no room but held ones calls);
  `may_start` says whether VT's call would heat now; with the limit on, `start_above`, `stop_below`,
  `openings_sum` (marked rooms by their cap, but in full with `valves_too_closed` and `valves_not_known`) and `openings_not_known` (how many valves
  cannot be read) give its figures; `limits_lifted_by` lists the climate entities of the rooms near
  freezing that lift the limits (empty where none does, none where not known). It is off
  while nothing is held back, control switched off or handed back included; and unavailable, never
  off, while the plugin does not know: before control's first step, after a step that failed, and
  while control waits for data.
- **VT is told when the plugin holds heating back** (W61). From version 14, VT asks one plugin whether
  its central boiler may heat. The plugin takes that place where control is set up, the limit of open
  valves, the outdoor cut-off or the least pause is on (the cut-off is by default) or the plugin may
  hold a valve open for the pump (W9; not beside a bypass), and Zone Boiler Demand is not set up. It
  answers "no" while "Heating held" is on; else it leaves the decision to VT's own thresholds.
  In a least pause it answers "no" until one of VT's activation delays before the pause ends, so
  that VT's wait and the pause end together; "Heating held" goes off then, and heat still waits to the pause's end (`may_start` stays false).
  It never answers "yes", as VT would obey that even in "Stopped". On a "no" VT turns its helper off,
  so Auto-TPI skips those cycles; one with heat for a part of it is still learned as a whole one. VT
  takes one such plugin at a time: one that comes later is refused, and where Zone Boiler Demand is set
  up the place is its own. Nothing that protects the boiler rests on that answer: the plugin holds the
  boiler itself, whoever VT asks.
- **What the analyses make of a hold** (W61). Time in which the plugin kept wanted heat back is neither
  the boiler's rest nor its cycling, no gap in the call, and no wait of a room that cannot call alone.
  A burn a hold ended is no failed ignition, and tells nothing of the boiler's own hysteresis. A start
  right after a hold of 2 minutes or more is counted as one after the limit of open valves let go.
  The breaks of a circuit that passes the limit (its own way) during a hold are not counted for the
  rooms: the boiler heats for that circuit then. The least pause (W4) never
  counts as what ended a burn: the burn, its break and its loss of heat are read as without it, and
  heat wanted in it counts as a call, so the pause is no rest of the boiler. A call that comes back
  in it is a return of VT's call at that moment; a circuit of other automation asking in it is
  none. A start right after it is told apart as "after the
  least pause", but where the limit of open valves had ended the burn before, or held on after the
  pause: then it is the limit's (with an advice where it is most of the starts: heat is wanted
  again as soon as the pause is over, so VT's thresholds and delay are worth a look). The journal
  tells no pause: there may be dozens a day. Time in which only held valves call (W9) keeps no wanted
  heat back, so it counts as the boiler's rest: nobody waits for heat then.
- **The least pause after heating** (W4, the owner's yes of 2027-01-01; principle 12, exception 9).
  The option is in "Control mode" at the advanced level, off by default, after the limit's fields;
  with it the length, 3 to 10 minutes in steps of 1, 5 when switched on. It is shown where VT asks
  a decider (from VT 14) or where one is stored; a stored one goes on acting and can be switched
  off. Refused: a length outside 3 to 10, or no number.
  - *What it counts from.* The step at which the plugin turns heating off, for whatever reason but
    a hand-back; heating means any heat asked of the boiler, a circuit of other automation or
    the second circuit alone included. A change of who is heated with no step without heat between
    is no stop. The moment is stored with the last command and given back after a restart, for
    the pause's rest only; control switched off and on inside a pause keeps the rest — but not
    where Home Assistant restarts while control is off: the boiler was handed back then. A moment in
    the future (the clock set back) counts from now: never longer than set.
  - *What it holds.* Every asker, frost calls and ticked circuits included, on both paths. Hot
    water is not held, and the pause counts under it. The rooms' claims on the water stay, so no
    mixing valve closes for it. It never stops a burn: where heating goes on, it holds nothing, and
    a kept "heat" after a restart goes on. The limit of open valves is judged beside it as ever;
    where both hold, the pause's reason is shown, but for the one step at which the limit ends the
    burn: that names the limit.
  - *What tells it.* The reason `least_pause` on **Control state**, **Heat call**, **Gives no
    heat** and "Heating held"; the end of the pause on the status (`pause_until`); in the
    diagnostics and the AI assistants' tools the same: `on`, `problem`, `minutes`, `waits`,
    `ends_at`. A stored value that cannot be used gives the repair "The least pause's settings
    cannot be used".
- **The last valves held open for the pump** (W9, the owner's yes of 2027-01-01; §9 and principle 12,
  exception 10). After a burn most boilers let the pump run on for some minutes. Where VT has shut
  every valve by then, the pump pushes against shut valves. The option "Keep the last valves open
  until the pump stops" puts the closing of the last open valves off until the pump has stopped. It
  is in "Control mode" at the advanced level, off by default. A bypass or a low-loss header is still
  the sure way.
  - *Where it is offered.* Only where it can act: VT 14 or newer, no bypass or low-loss header ticked,
    and a room with a fitting valve. Once on, it stays shown with VT 14, so that it can be switched off
    where it does nothing. Hidden, what is stored stays and does nothing. Switching it on is refused
    while VT has handed no room over, as at a first setup or while VT reloads. The form says where it
    never or seldom acts: a bypass, no flame signal, no fitting room, the choice "No, alarm only", and
    the rooms it leaves out.
  - *Which valves.* A valve VT regulates in percent itself (an "over climate" thermostat with direct
    valve control), in a room whose every circuit is fed straight from the boiler or behind a valve
    with one fixed setting. Not: relays, "over valve" thermostats, heads that regulate themselves, a
    room behind a mixing valve the plugin runs, on the second circuit the boiler mixes or on a
    circuit run by other automation, a room left outside the boiler on purpose, and a valve two
    thermostats name.
  - *When it begins.* VT asks to close a valve for its regulation, not for another reason; the plugin
    has seen VT open that valve since the last start; the valve is open; the plugin controls; and a
    burn for the rooms runs or its pump runs on. With "No, alarm only" every other valve must be shut
    and no other room call: it is the last one. Beside a room that is not known nothing is held then.
    With the limit of open valves on, the valve is held where the others, held ones counted, do not
    reach the stop sum without it, beside a room that is not known too: the limit itself counts a held
    valve as nothing, and ends heating after its wait at the latest.
  - *What it does.* The valve stays exactly where it stands. The plugin first stores a note of what VT
    asked for, then answers VT that it takes the closing over; where the note cannot be stored in
    2 seconds, VT closes as usual.
  - *When it is never held, and ends at once.* Control off, handed back or blocked; the boiler's fault;
    VT's "Stopped"; hot water; the outdoor cut-off holding; neither pump, flame nor relay known; the
    room not in heating mode, its window open, or shed by VT; its temperature not trusted or its
    setpoint not known; the room more than 1 K above its highest setpoint of the last 30 minutes; the
    boiler heating for others.
  - *When it ends.* At the first of these: the pump has read off for 60 seconds after heating stopped;
    without a pump signal that can be believed, 5 minutes after the later of the plugin's stop and the
    flame going out; other valves are open enough; 20 minutes after heating stopped, at the latest. VT
    opening the valve again ends it at once: the valve is VT's.
  - *The closing.* The plugin writes the closed position VT asked for, and its counterpart to the
    valve's closing entity where there is one. It reads back after a minute, and writes again 1, 2, 5
    and 10 minutes after the first writing, then every 30 minutes, until the valve reads closed or VT
    moves it. The note outlives a restart: the next start closes what was left, unless VT wants the
    valve open by then. When the plugin stops or unloads, it writes every held valve closed once more.
    From 10 minutes after the first writing on, the valve no longer counts as held: the alarm names it,
    and the plugin goes on trying.
  - *When the plugin lets go of a valve without closing it.* VT no longer regulates it, as its
    thermostat was changed meanwhile to a relay, the head's own regulation or another valve; or it has
    been gone from Home Assistant for 10 minutes. The plugin never writes a valve VT does not
    regulate. Where the valve does not read closed, a repair names it, unless another thermostat now
    drives it.
  - *The boiler does not burn for held valves.* A held room calls for nothing and claims no water.
    Where no other room calls, VT's call counts as its "off" (principle 12, exception 10).
  - *The price.* A held room gets a little of the last heat: in the simulator at most 0.02 K more on
    the day's highest temperature, with the same use of heat and at most one start a day more. An earlier trial of these rules, with more
    kinds of houses, had 0.37 K in the held room and 2.5 starts a day more at worst.
  - *What it gains*, in the same simulator, in minutes a day of the pump running against shut valves:
    with every valve in percent, 4 to 6 on average and 17 at worst fell to 0, whatever the limit's
    choice. Mixed with relays it helps only in part: with the limit on, 3.1 fell to 1.5 or 14.4 to 11.1
    on average, by how the rooms call, and the worst day from 47 to 36. It is a simulation, no promise
    for a house.
  - *What tells it.* The binary sensor "Valve held open", with the rooms, the valves and since when, on
    until the valve reads closed or the alarm takes it over; picked as SmartPI's
    "disturbance" entity it keeps SmartPI from learning from that warmth. The reason `only_held_valves` on **Control state**, **Heat call** and "Heating held"; the alarm "A held
    valve did not close", 10 minutes after the first writing, with a repair; a repair for a command
    that came late and may have shut a valve VT had opened, and one, which outlives the plugin, for a
    valve that may have been left open: let go without closing (above), or the plugin stopped for good,
    or no control running that could raise the alarm. The user can dismiss that one; it goes by itself
    where the valve reads closed 2 minutes later, or once the plugin sees it closed or moved. The page,
    the journal (one start for each room, and one end with its cause, at most 24 pairs a day), the
    diagnostics and the AI assistants' tools.
  - *Tried so far* in the simulator and against the code of VT 14.0.0-beta1, a pre-release, not with
    real valves.
- **Frost protection is VT's** (I12, decision 4): VT's frost preset on a thermostat, or VT's
  central mode "Frost protection", makes a cold room call; VT's central boiler turns the helper
  on, and the plugin heats as for any call. The plugin's own frost protection (decision 4 of
  2026-09-26/27) — its limit and release, the zones it watched, the per-zone answer "closes when
  VT switches it off" and the closed-room issue — went at I12.10, with a one-time warning where
  control was set up. While control does not hold the boiler and nothing else heats, the alarm
  "handed back in frost" still tells of a room below 5 °C (S-57). Above the outdoor cut-off's
  threshold VT's frost calls are held off like any other call. So they are while the limit of open
  valves holds, its lock with no time limit (principle 12, exception 8), but for a room near freezing
  that lifts the limits; where a room is near freezing and does not, below 5 °C and until 7 °C, the
  lock's repair says so.
- **VT's activation delay is VT's own** (I12.8): VT's central boiler waits it out before it turns
  the helper on; the plugin times none of it, but where it was heating it holds heating on
  through the wait for VT's delay and 30 s at most (above). While VT waits — its event said so
  and the helper is still off — "off" carries the reason `activation_delay` and when the delay
  ends. The delay the plugin carried over from VT (decision 5) went at I12.8. Two things follow from
  W61: the delay, at most 5 minutes of it, where that is longer than the plugin's own field, is also
  the opening time by which the limit of open valves counts a relay; and after a hold VT was told of, VT waits it anew.
- The water temperature follows the curve on the effective outdoor temperature, within the
  limits, and changes at the ramp's rate, in K per minute, at every step. The ramp is skipped
  for installation limits — the highest water temperature, a circuit, the boiler — where the
  last setpoint is above the limit (the setpoint then goes to the limit at once), for the first
  setpoint of a session and where no ramp is set, not for a falling curve (S-23; kept by the
  owner's decision of 2026-11-30, the plugin's choice from its simulation,
  [literature](literature.md)). Two things differ from the ramp (W55): a group that begins to
  call and needs warmer water is served at once, to 2 K below its water, and the fall after
  such a group has its own rate where the field "Floor curve ramp" is set (§5, "The hold").
- **The effective outdoor temperature** is the lower of the current one and its moving mean, so
  a cold snap is followed at once and a mild spell only slowly. It is **one value for the whole
  house**, which every curve reads — the main curve and each mixed circuit's (I28.2, the owner's
  decision of 2026-12-09 after the literature). The makers damp the outdoor temperature once, as
  a property of the building, never by circuit or emitter type: Siemens RVS46 (line 6110, 15 h by
  default, "10–20 hours … most types of buildings") and LMS14, Viessmann Vitotronic 200-H (coding
  90, 21.3 h, in its general group), Buderus RC310 ("Dämpfung" by building type, one setting for
  the system, changes acting within three hours by default); Siemens Synco has it per circuit,
  but as a building value. A circuit differs by its own curve, its maximum and its valve. The
  mean's time constant is 3 h; 12 h where any room of the house, on any circuit, has underfloor
  heating, read from the rooms VT hands over (I13.8, I28.2; provisional). Concrete floors make
  a building slow (Kull et al. 2020), and 12 h is the plugin's reading of Siemens' 10–20 h in its
  own form. The makers mix the current temperature and the filtered one, half and half, the same
  way up and down; the plugin's lower-of-the-two is its own cautious choice, never colder water
  than such a mix with the same filter. Before I28 the 12 h held only where the curve's own
  circuit had an underfloor room. The other side: after a short
  cold dip within mild days the 12-h mean still holds the mild days, so the water comes back to
  the current temperature's sooner — never below it. The plugin records no building mass (it
  went in I8, decision B5), so a heavy house with radiators keeps 3 h, and a single bathroom
  floor switches the whole house to 12 h — the side with more heat. The hold of the last value
  when the readings are lost is its own, 1 h (the owner's decision of 2026-11-30; 3 h before,
  decision 9): no maker holds a reading for hours ([literature](literature.md), Safety).
- **The lowest water temperature** (decision 2; the key `hard_min`) bounds the curve from below,
  10–75 °C (50 °C until 2026-11-30: a standard boiler's manual may ask more), set by the user like
  a curve setting. Its default follows the boiler's technology, asked on the mode panel for a
  boiler that burns fuel (the owner's decision of 2026-11-30; `core.limits.LowestWaterRule`):
  condensing 20 °C (Vaillant's VRC 470 defaults to 15 °C); low-temperature 40 °C, the upper end of
  EU Directive 92/42's 35–40 °C; standard none — the form asks its manual's value (ASHRAE
  Guideline 36: 68 °C for non-condensing plants); a boiler that burns nothing 20 °C. It is stored
  with the technology it was entered for (`hard_min_for`): a low-temperature or standard boiler
  runs only on a value entered for it, else control is blocked (`lowest_water_from_manual`) — a
  stored value is never lowered nor dropped. An entry stored as "not condensing" before the
  question has no technology: its water-temperature control waits (`boiler_technology_not_answered`)
  and a fixable repair (`boiler_technology_missing`) asks low-temperature or standard and the
  manual's lowest water, with no default; monitoring goes on, the relay is not held, and a
  condensing entry is untouched (the owner's decision of 2026-11-30; no migration —
  `changed_defaults.py` has no "no new default", so a blocker and a repair of their own). Its
  text names
  both risks: too low — the boiler stops by itself again and again in mild weather, and a
  non-condensing boiler condenses in its flue (take the value from its manual); too high — warmer
  water than the rooms need. The plugin only suggests: the monitor judges the burns by 2 K bands
  of the water setpoint at their start, over the last 28 days (up to 180 where the plugin sets
  the water and a band is short of burns; after the lowest water is changed, only the days begun
  since the change count, in every band, so the evidence builds anew), and shows the evidence and
  a suggested value — one 2 K step, the judged band's upper edge, kept below the caps and never above 50 °C
  (provisional) — which the user enters. Where every band seen often enough is mostly short, it
  proposes nothing (`short_everywhere`): nothing seen says warmer water would help. An "about"
  estimate from the boiler's minimum power — the curve's own water, its shift included, at the
  outdoor temperature where the house needs that power (the diagnosis's crossover) — is shown
  beside it only where the minimum power, both building values counting and a curve exist, never
  for a non-condensing boiler (Q3.4; provisional). It holds only if the curve just keeps the
  rooms warm with the valves open, so it is worded so and never becomes the suggestion. Nothing changes by
  itself; "apply" comes in a later release. Where the boiler's own curve sets the water temperature, the
  plugin only suggests, worded for the device that sets it, never a parallel shift of that curve;
  no suggestion while a stand-alone installation is handed back.
- **The circuit maximum** limits the setpoint; the boiler may overshoot it, and the option's text
  says so. An information alarm rises when the measured flow stays above an alarm temperature for
  a time, both the user's settings at the advanced level, pre-filled with the circuit's maximum +
  5 K and 10 min (decision 10). It needs a flow reading, and a circuit with a maximum; without
  them it is inactive. On a circuit fed straight from the boiler and measured by the boiler's
  flow, it is not judged while hot water with priority runs, and its wait starts anew after it: the
  circuit gets none of that water (the user's decision, 2026-10-12); hot water not known is
  counted, so a real overheat is not missed.
- The outdoor temperature comes from the outdoor sensor, else from the weather entity; a sensor
  found stuck is replaced in the same way, with an alarm, and one found deviating from the
  weather entity gives way to it only while the weather entity reads colder — the colder value
  asks for more heat, which the valves throttle — and, without a weather reading, where the
  check saw it read warmer (decision 12). A sensor is not taken back on a later verdict alone:
  control keeps it left out until there is evidence it is good. One found stuck stays out until
  its reading is 0.1 K or more from the value it was stuck at (the band the history keeps as a
  change), whatever the weather entity does; on an OpenTherm Gateway a reading of exactly 0 is no
  such evidence (the gateway shows 0 after a reset), the next other value is. One found reading
  warmer stays out, where the weather entity gives no reading, until a check taken with a fresh
  weather reading finds it good or colder; with a weather reading the colder of the two is used,
  as above. With none it still counts while it reads colder than the stand-in (the held value, or
  the mean), which is kept apart: once the sensor reads warmer, the stand-in is back, and the
  source stays the stand-in's. A stuck one is never used. A missing,
  unknown or failed check ends neither. A restart or a reload keeps the finding; another outdoor
  sensor entity drops it, and so does removing the weather entity; a changed weather entity drops
  only the warm one, which was judged against the old entity. Without either, the last effective
  outdoor temperature holds for 1 h (the owner's decision of 2026-11-30, from the makers' manuals: a
  wired sensor's fault switches at once, a bus value is declared lost after 5–60 min); then (the
  owner's answer of I14.11, as Stiebel Eltron's EAC 5 does) the time-weighted mean of the plugin's
  recorded outdoor readings over the 24 h that end at the last good one stands in, held while the
  readings stay lost; where those readings cover less than 6 h of the day, the curve's water at −15
  °C, the shift in it (no field) — the design point, as Buderus and Remeha take it; most makers
  assume 0 °C, which on a −15 °C day leaves an unknown house near 10 °C. Always within the limits,
  the circuit's maximum among them. While the sensor is left out, that mean rests on the weather
  entity's recorded readings alone, not on the sensor's. Once both are missing for 15 min (inside
  the bus devices' 5–60 min) while control runs, a repair issue (warning) says what the water
  follows — the last reading and until when, the mean, or the cold-day value — its text following
  the source, and, where the sensor is left out, saying so and why; it goes once a reading returns
  or the sensor is trusted again. The alarm "Control: outdoor sensor left out" is on while control
  keeps the sensor out as stuck or reading too warm (its attributes `reason` and `since` say
  which and from when), not for a
  sensor reading colder than the weather entity, which is used; the hidden "Outdoor sensor problem"
  still shows that case; the control state's `outdoor_source` names the source — `sensor`,
  `weather`, `held`, `average_24h` or `cold_day`.
- **The comfort correction is not offered** (the owner's decision of 2026-12-08): principle 13's
  bounded learning above the curve, with its trim below it. Its code is inert behind
  `COMFORT_CORRECTION_OFFERED` in `control_config.py`. It does not meet its aims and may be
  removed or replaced; a separate analysis decides.
- **A room short of its setpoint, and windows.** A zone counts as short against VT's setpoint,
  whatever its algorithm — in the long-run rule and in the critical zone (G11 C's +0.5 K band
  for SmartPI's learning phase went with I12.9). Windows are VT's to act on (I8.1b): a zone VT turns off or lowers for a window no longer
  asks, nor looks short; the plugin has no window handling of its own that touches heating. It only reads windows — from VT holding a zone off, VT's automatic detection and the window sensor VT names — to leave a room out of the long burn's judgement and to pause its "water too cool" (I16.1).
- **The heating curve by slope and shift** (I14.11; the owner's notes 14, 16, 17, after I14.10's
  look at boiler makers' curves), changed on the Smart Boiler page (I14.12). From a fixed room reference of 20 °C: water = 20 °C + shift +
  35 K × slope × ((20 °C − outdoor) / 35 K)^(1/1.2) below 20 °C outdoors, 20 °C + shift above —
  the slope is the mean rise per degree down to −15 °C. The slope 0.2–4.0, by default 0.5
  where every room the curve serves is underfloor, else 1.2 (I14.12, the owner's decision of
  2026-11-30: the makers' usual starting values), stored once at the first save of the control
  section or at the upgrade (minor version 29) — never computed later, so the rooms changing
  never moves the water; the shift −15 to +15 K (0). The bend is one constant in the core, 1.2 — a fixed mild bend between
  underfloor 1.1 and radiators 1.3, so the emitters do not decide it (the owner's answer 1b,
  decision 2, 2026-11-29) — with no field. No room temperature is asked — Auto, Manual and the rooms Auto left
  out (G11 D) went — and the rooms no longer bend it. A curve above the highest water temperature
  is cut there, as a boiler's own limit cuts its curve; the lowest water temperature must stay
  below the curve at −15 °C. An upgraded entry gets the slope and shift fitted to its old curve,
  the exponent as entered, else as its rooms gave it. The new curve is never colder than the old
  one from its design point down to −25 °C, or 10 K below the design point where that is colder
  — too little water on the coldest days is the harm, a little more is not (J4 finding F26,
  2026-11-30) — and, within that, the largest difference over the heating range (the design
  point to 15 °C outdoors) is the smallest the slope's 0.01 and the shift's 0.1 K steps allow.
  For curves of the usual shape (a design point of −15 or −20 °C; 35–70 °C straight, 30–45 °C
  underfloor, 45–75 °C radiators, 50–75 °C convectors) that is within 1.6 K for straight curves
  (1.0), 0.4 K for underfloor (1.1) and radiators (1.3), and 0.65 K for convectors (1.4). Above
  15 °C outdoors, where little heat is needed, the difference can be larger.
- **"Off"** goes through the heating switch (built-in OTGW: `CH=0`, held, with `CS` of at least
  8 °C; a relay: the relay off). Control without a usable heating switch is blocked, and such
  installations get the monitor, as is decision 1's alternative (a low `CS` with `CH` left alone).
  The research of 2026-09-27 found no boiler where a low setpoint with CH enabled stops the CH
  pump (Q3.2); only the user lifts the block, at K4, whatever the research finds (decision 11,
  answer K). A boiler that ignores "heating off", or "heating on" (decision 4 of
  `docs/en/development/plans/plan-0.2.3.md`), from the start of the session is treated in the same way: control is
  blocked and the boiler handed back, with an alarm, and a blocker names the reason until the user
  switches control off and on after fixing it (answer O).
- **No sign the boiler heats** (the water-temperature paths; decision 2 of `docs/en/development/plans/plan-0.2.3.md`): a
  lockout, a panel set to summer or a gas fault leaves every read-back confirming the plugin's
  values. Heating commanded while a zone calls and, for 30 min running (provisional), the flame
  known off — or, with the flame unknown, no rise of the flow temperature of 5 K — while the flow
  temperature, where known, stays below the plugin's setpoint, raises the information alarm "no
  sign the boiler heats" and a warning repair issue. Never a hand-back: control goes on writing.
  Both stay until a sign of heat outside a hot-water draw — the flame on, the flow risen 5 K, or,
  with the flame unknown, the flow at the plugin's setpoint — or until control is switched off.
  The count starts again whenever a condition ends and after a hot-water draw; with neither the
  flame nor the flow known, nothing is judged. The relay path has its own proof of heat (§5).
- **The modulation cap** (I13.7) is gone (I14.3, the owner's decision of 2026-11-29): a boiler's
  power is the boiler's, matched by an installer in the boiler, and a cap moved from Home
  Assistant showed no gain. Now a cap an earlier version (0.2.3-beta.1) left is no longer
  released, and nothing is written to the boiler for it. Where the plugin's saved data still says a
  cap may be in force, a persistent repair issue says so once, when that data is read at a start,
  and stays until ignored, with the way to undo it by hand: on an OpenTherm Gateway, clear its
  override; elsewhere, set the device's maximum modulation back to its own value; none where the device's
  values lapse by themselves.
- **Boiler protection** follows the boiler's own logic. Two optional signals take binary sensors the
  user maps: "the boiler's own low-water-pressure fault" (simple level) and "another fault the
  boiler reports as stopping it" (advanced) — on `opentherm_gw` the boiler's "Low water pressure"
  and its other fault sensors, on ESPHome its fault binary sensors, on EMS-ESP no standard one
  (model-specific service codes) (Q3.9). On OTGW such a flag counts only while the boiler's "Fault
  indication" — a third optional signal the user maps, none by default — is on, as the gateway reads
  the fault details once per new fault and never again after it clears; without it mapped, a
  gateway's fault flag stops nothing and the feature names what it lacks (provisional). While
  either reads a known "on" for 5 min (provisional), control
  sends its usual "off" with no hand-back and no latch, and heats again
  by itself in the step where every mapped fault reads off, unknown or unavailable (an unknown fault
  counts as no fault). Without a mapped fault, low pressure raises only an "add water" notification,
  at a threshold the user takes from the boiler's manual — none by default. A broken or silent
  pressure sensor never stops heating. The high-pressure warning and alarm have no default either:
  the user enters them below the safety valve's rating, read on the valve itself (often 3 bar in
  Europe, about 2.1 bar in North America), as the field's text says (decision 13 of
  `docs/en/development/plans/plan-0.2.3.md`). High pressure and hot flue gas inform, with a notification that says what
  to do: read the safety valve's rating; let water out only with the heating off and cold. With
  enough data a warning comes earlier — "your pressure keeps falling — there is a risk of a
  leak" — judged with the water temperature taken into account, since heating the water changes
  the pressure, and only at still moments, the flame off; where the pump's signal or the boiler's
  heating mode is known, moments with the pump still and with it running are never compared with
  each other, as the pump's push adds to the reading (I31.10).

Fixed safeguards (principle 11), for every write — flow setpoint, CH on/off,
the thermostat-like mode's values (later) and a relay:

- No write without fresh input data — the data the decision uses: for water-temperature control,
  flame and flow known; for a relay, the relay itself (§5 class 3). One freshness rule serves the
  monitor and control: a signal is fresh while its entity is available and, where it has an age
  limit, while its last report is within the limit — each signal by its own limit, the flame's
  included, and the weather entity by a limit of its own. A steady reading is not a stale one —
  many sources report only on change — so a limit is never assumed (I6, decision 9; provisional): the user's own (0: none), or, left empty, one a source earns once it has been seen
  repeating an unchanged value (a report with nothing changed since, by its own change time) at
  least four times in the run — five times its median heartbeat gap and at least twice its
  second-largest (I13.2), 10 to 30 min for the boiler's
  signals that control, the boiler's protection, the hot-water request or an alarm reads by their age, 10 min
  to 12 h for the others — only shown, such as the boiler's failed-ignition and flame-loss counts,
  so a count an automation reads hourly is not stale between its reads (the owner's decision of
  2026-12-06) —, 3 to 12 h for the weather; a change-only source never earns one, so a source that
  freezes without going unavailable is not caught, and the option's description says so. On the
  OTGW firmware over MQTT and EMS-ESP the plugin listens to the device's own MQTT repeats
  (reading only) and takes them as the signals' reports, as Home Assistant writes an MQTT entity
  only on a change — a message only where it holds the signal's value: never an empty one, and on
  EMS-ESP's JSON boiler data only one with the signal's own field (I19.4), so a value that froze in
  messages without it goes stale. Gateway connectivity is part of freshness (its entities go
  unavailable); a silent drop of the OTGW firmware's MQTT is seen through its availability topic
  within about 90 s, while a broken link between its ESP and its PIC is not seen through Home
  Assistant at all — the option's text says so (Q3.6). A 0 from a value outside the gateway's
  regular polling counts as unknown, and bounds fall back to safe defaults (0.2 reads no such
  values).
- A lost boiler link — flame or flow not fresh for 5 min within the last 10 min, so a link fresh
  one step in five is still lost — stops every write; the alarm "boiler link lost" rises whenever
  control is on and the link is lost, whatever blockers or a latch show, and control
  hands back: with a thermostat, the thermostat takes over; stand-alone, heating stops. It
  resumes once the link has been fresh for 60 s without a break, for 10 min where the loss
  began within 1 h of the one before (provisional). A relay out of
  reach instead raises its own alarm after 5 min, with no hand-back (§5 class 3). A failed
  outdoor sensor is not a lost link: it leads to the fallback setpoint, never to zero heat.
- Every value within hard limits — the lowest and the highest water temperature — with two
  exceptions that have checks of their own: "off" — where a path may write it as a low setpoint
  (blocked by decision 11 of `docs/en/development/plans/plan-0.2.2.md` unless K4 lifts the block, EMS-ESP's own
  setpoint 0 excepted, I6; elsewhere "off" is the heating switch or the relay) — a low setpoint at least 1 K below the lowest
  water temperature (P-43) and within the target's range; on OTGW `CS` is never written below
  8 °C as a setpoint, as lower values do not lapse (`CS=0` at hand-back cancels the override and
  is not a setpoint, S-59) — and the hand-back value (§5, the safe hand-back). "Off" is refused
  within 0.5 K of a hand-back value declared "the device's own control resumes" (S-49). The
  thermostat-like mode's
  values (later) stay within plausible room bounds.
- **Hot water is never written** (I22, the owner's decisions of 2026-12-08; I14.21's exception
  withdrawn): a gateway may keep the hot-water setpoint in memory that wears with writes — the
  OTGW stores every new `SW=` in its EEPROM —, so "heat hot water now" only asks the user's own
  automation (§7). The one write left is the first start's return, once, of a setpoint the
  removed built-in "heat now" left raised, through the user's own entity and only where it still
  shows the raise; with no write left, a repair names the value. The hot-water enable (`HW=`) is
  never sent.
- Nothing is written to the boiler's persistent memory: control writes only to targets declared
  expiring (repeated every 30 s) or held (the device keeps the value; the plugin sends it on a
  change, after the device returns and every 5 min, with no echo required — provisional — which
  replaces "written on change only"). A setpoint target declared persistent, or of unknown write
  type, keeps control off, with the reason shown; a heating switch declared so is not used (the
  user's decision, 2026-09-25), and without a usable heating switch control is blocked (decision
  11). The OTGW's `CH=` is held: the PIC keeps it until `CH=1` or a reset; the plugin sends it again
  with every `CS` keep-alive (30 s; provisional), as it lives in the PIC's memory, not the
  boiler's, and an untraced PIC reset would otherwise lose "off" for up to 5 min where no heating
  read-back is mapped. The risks of "held" (S-12): a parameter the boiler keeps in its memory (for
  example EMS-ESP's `heatingtemp`) but declared held is written at every change and every 5 min —
  about 288 writes a day; the last held command, "off" included, stays while Home Assistant is down.
  There is no exception: the hot-water setpoint, the one exception granted on 2026-11-29 (I14.18,
  never released), is no longer written by the plugin (I14.20, 2026-11-30) — the boiler keeps its
  own, and a change made from the Smart Boiler page is the user's own action on the user's own entity.
- Inside, temperatures are in °C and differences in K. Everything the user sees and enters is in
  Home Assistant's own unit, °C or °F — differences too, never K (I14.13, the owner's decision 3):
  the forms show values, limits and steps in it (whole °F where °C takes halves or wholes, tenths
  where it takes tenths, the limits inside the plugin's own) and store °C, a value left as shown
  kept exactly; the Smart Boiler page, the cards and every message (each degree a text names is a
  placeholder) use it; temperature sensors keep °C with their device class, so Home Assistant
  converts them; attributes holding a temperature or a difference, and units per kelvin
  (degree-days, the loss, gas per degree-day), follow Home Assistant's unit, as its climate and
  weather entities do; the diagnostics keep °C and say so. Switching Home Assistant's unit changes
  nothing stored and nothing in control. A value goes to an
  entity in the entity's own unit (°C, °F or K), rounded to its step inside the limits and
  compared after rounding; its range is checked in the same unit; an entity in any other unit, or
  a setpoint entity with a step above 1 K, keeps control off.
- A write-rate guard against a runaway loop: a write repeated within one control step waits for
  the next one.
- Every write is read back; a command the boiler ignores is reported, never assumed applied. The
  state shown is the value the boiler confirmed, or unknown — never the requested one. Heating
  on and off is confirmed where the device reports it, and marked unconfirmed where it does not.
  A read-back taken from the written entity itself confirms nothing and is marked unconfirmed —
  except a relay's own reported state, which confirms the relay (not that the boiler heats). An
  entity with `assumed_state`, or with no report independent of the plugin, is "unconfirmed" and
  says so (S-09). An `unknown` target is written, and counts only once it is read back (S-28). An
  OTGW read-back is confirmed by the gateway: `TSet` shows what the gateway sends, not what the
  boiler accepted.
- **Changes seen in the read-back** (decision 6, answers C, D, E, H, L, N, O) fall into four
  classes; the plugin never fights another controller. The matrix below says which is which.
- Every exit — unload, reload, error, data loss, an alarm set to hand back, the plugin's own
  monitor failing for 5 min (answer I), a step aside — stops every control loop but the
  hand-back's own retry, and makes the safe hand-back (§5), clearing every override. One exit makes
  none: a settings save while control heats through a setpoint that lapses by itself within a
  minute (an OpenTherm Gateway whose setpoint is written as expiring and whose release is the
  hand-back, stand-alone with nothing on the thermostat terminals or with an OpenTherm
  thermostat; or a picked entity, EMS-ESP's included, with an expiring setpoint, the timeout as
  its hand-back, no heating switch or an expiring one, and a timeout of one minute),
  where the saved settings keep control on, the write path and the connection are the same and no
  hand-back is owed. The old run writes its last keep-alive and stops; the new run takes control up
  within the lapse. The journal reads "Control kept the boiler through the settings save (no
  hand-back)", then "Control holds the boiler". If the new run does not come back in time, the
  boiler's own
  control returns within the lapse; on a stand-alone gateway heating stops. Every other case hands
  back as above: ESPHome, a held entity or one not declared expiring, a relay, a held mixing valve,
  a save that switches control off or changes the write path or the connection, a hand-back owed, a
  reload from Home Assistant's integrations page, a disable, a removal, and Home Assistant's own
  restart. The checks
  that let control resume by itself keep running where an exit allows it: the plugin's own
  monitor (answer I) and the lost boiler link.
- **A session** is one stretch of control, from switching control on to switching it off; the
  "Restore control" button of a repair starts a new one. A restart or a reload starts a new session too, a settings
  save that keeps control included: what a session holds begins afresh, while the control state —
  the wish, the latches, an owed hand-back, the last command restored in the recognition period — is kept (`docs/en/development/plans/plan-0.2.2.md`, Terms).
- A hand-back write is not a control decision: no guard holds it back — not freshness or the
  write-rate guard — and its value (e.g. `CS=0`) is not bound by the hard limits beyond §5's. A
  pending hand-back is stored, shown and retried every minute until it is confirmed (§5 for a
  target another controller takes; a mixing valve the plugin no longer drives is told with
  one repair issue, kept until confirmed, and not retried), and it outlives restarts and
  option changes: a change that
  would drop it is refused, or a unit that only hands back keeps retrying, with a repair issue. A
  setup that fails sends an owed hand-back first, and reports it by a persistent issue if it is
  still owed when setup gives up. Where a hand-back stops heating — by the options that can be
  read, or those the control was taken with — and the stored wish is "control on", a failed setup
  also raises at once a persistent error-level repair issue: the plugin did not start and the
  house is not heated (decision 12 of `docs/en/development/plans/plan-0.2.3.md`).
- **The control state** — the "controlling" marker, an owed hand-back and the options it was taken
  with, the latches, the user's on/off wish, the last command given to the boiler — is saved at
  once and atomically, and read cautiously. A store lost, damaged
  or unreadable for an entry that ran before means "was controlling": a full hand-back first
  (answer K). After a restart without a clean stop, a hand-back is pending until control resumes;
  after any restart control comes back as the user left it, from the stored wish (I11: the
  setup gives it back; answer K's disabled switch entity is gone with the switch).
- Control's state and its switching work whatever else is broken: the state's availability
  follows the control unit, not the monitor. If the plugin's own monitor fails for 5 min, control hands back, and resumes by
  itself once the monitor works again, with an information note (answer I).
- Control only with a known hand-back and, for setpoint control, a source for the confirmed
  setpoint.
- In the thermostat-like mode (later) values go to the boiler only from a zone asking for heat
  with valid readings; without one they are cleared, and the boiler's own control carries on.
- The DHW-enable bit stays as it was before the plugin took over.

The four classes of a change seen in the read-back:

- **Lost command** — the read-back is back at the state from before the plugin (the baseline: the
  first known read-back that is not the plugin's value; with an OpenTherm thermostat, its own
  request, where the optional field for it is mapped) and there is a trace of an outage within the 5
  min before: the target, its read-back or another entity of the same device was `unavailable`,
  `unknown` or missing, or the gateway or device restarted — on `opentherm_gw` and ESPHome a restart
  shows as entities going `unavailable`; on the OTGW firmware's MQTT and EMS-ESP a quick restart may
  show nothing but a restarted uptime, which the plugin reads only where the user maps an optional
  restart indicator (Q3.7; provisional). A PIC reset during bus traffic and a Data-Invalid reply
  to ID 1 leave no trace at all. A single such fall-back without a trace is a lost command too. The
  plugin sends the command again at once — both targets as one loss — with no alarm; 3 losses within
  24 h raise the information alarm "commands lost", never a hold. A second untraced fall-back within
  60 min that no send explains counts as another controller; a send explains a fall-back when it
  comes before the plugin's latest send was read back as its value, or within 120 s of a send of a
  new value (answer E) — not the one rewrite, even where it carries a new value: a fall-back after
  it is the next change, and the plugin steps aside (decided by the user, 2026-10-13).
- **Ignored from the start** — the boiler never takes the value: never read back as the plugin's for
  longer than 120 s after each of the session's first 3 sends (provisional). The plugin stops
  sending it for the session and says "the boiler does not accept the command — check the settings";
  the other target goes on; no block, no latch but for the exceptions below (answer O; the session
  after a step aside, under "Another controller"); tried again at the
  next session.
  Where a hand-back stops heating — stand-alone, a value declared "heating stops" — the house is
  then not heated, and an error-level repair issue says so; it is tried again at the next session (Z4-11). A fall-back to the baseline
  without a trace after every send from the start of the session stays here. Except (answer O):
  where the heating switch's "off" — or "off" written as the setpoint itself, as EMS-ESP's 0 —
  is ignored from the start, control is blocked and the boiler
  handed back at once, with an alarm, and a blocker names the reason until the user switches control
  off and on after fixing it; for a relay, the notification says the boiler may keep heating. Its
  "on" ignored from the start is treated the same (decision 4 of `docs/en/development/plans/plan-0.2.3.md`): control
  blocked, the boiler handed back, and an error-level notification that the boiler does not take
  heating; the blocker stays until the user switches control off and on.
- **Clipped** — one lower value, within 0.5 K, whatever the plugin sends (across at least 2 sent
  values at least 1 K apart): accepted as the boiler's own limit, information only; the plugin
  keeps sending its own value and never learns the clip as a limit (provisional). A clip of a
  setpoint that stays flat cannot be told from another controller (a known limit).
- **Another controller** — a value held for 2 steps that is none of the plugin's, its previous one
  while that is exempt (below), the baseline, the thermostat's own request or a clip: rewritten once
  (remembered for its day, through a clean restart and through switching control off and on); a
  second change within 24 h, or the rewrite not read back within 120 s, makes the plugin step aside
  — the full safe hand-back of every target, a relay set once to its rest state and then left alone
  (answers H, L) — with a notification and a latch, stored through reloads and restarts, until the
  user restores control. Nothing returns control by itself, however long the other controller is
  quiet (the owner, 2026-12-25; it replaces the optional return by itself of decisions 6 and 10 of
  `docs/en/development/plans/plan-0.2.3.md`, and the options are removed at the update). The user restores
  control with the button of the repair issue — the dialog "Restore control", which does what
  switching control off and on does, in one step under the unit's lock, with no "off" stored in
  between — or by switching control off and on. The one rewrite and the day's probes are kept, so
  a controller that still writes makes control step aside again at its first judged change. One
  that only holds a value does too: where the step aside was found on the setpoint's own read-back,
  the session the button or off and on starts takes a setpoint "ignored from the start" for another
  controller — a boiler's own warmer lowest water included, which cannot be told from one. Not so a
  read-back below every value sent and not the one held at the step aside: it may be the boiler's
  own limit and only informs. A restart or a reload starts an ordinary session. All
  blockers, freshness, limits and VT's decision judge the first step after it: the button never
  forces heat. While any other blocker holds, the button changes nothing and says so, and the
  issue stays. The button is on the one latch issue for every cause: wherever this
  document has switching control off and on end a latch, the button does too. The reaction "information" for
  another controller no longer exists.

The plugin's previous value is exempt from judgement — a late echo, or the device holding it —
until the plugin's new value has been read back by its own echo: a report at least as new as the
send, and not one that may still be the echo of an earlier send of the same value (the value
between not read back since, and that earlier send less than 5 min ago); a stale report never
counts (Z4R3-01). For a two-valued target (the heating switch, the external-control switch) only
until then or until 5 min (300 s) after the send, whichever comes first, the value from before the
plugin included (decided by the user 2026-10-03). Those 5 minutes start again at every change sent
(not at keep-alives, the OTGW's 30-s `CH=` or resends), so the heating switch also has a stuck
test (KD-01, provisional): once its read-back has not changed while the plugin sent the other
state at least twice — each send counted only once it has gone unshown three times the longest of
the last ten echo delays plus 30 s (since Home Assistant last started), that delay trusted from
three echoes on (KDF-01) — the first of them 5 min ago or more, the read-back is judged by these
classes whatever the exemption: a stuck switch, or an automation putting it back where no step
sees it, is judged within about 5–11 min of the first ignored command for VT cycles up to 10 min
(longer ones: about a cycle plus a minute). A polled read-back learns a long delay, so its short
pulses never count; a poll locked to VT's cycle (its interval a divisor or a multiple of it) can
still sample the same phases for good and look stuck, pulses shorter than about a minute never
count, and a switch stuck before three echoes were seen is left to the 5-min window (known
limits). After that, a read-back at the previous state is judged by these classes: back at the
baseline, by the fall-back rules (answer E); otherwise another controller. A two-valued echo, or a
polled read-back, slower than 5 min is judged too — the heating read-back's field asks for one
that reports a change within about a minute: a slower one delays noticing a change, and one slower
than 5 min can make the plugin wrongly step aside (a known limit). A heating command lost without
any trace of an outage is therefore sent again after up to 5 min; one lost with a trace, at once.
A setpoint keeps the exemption — a boiler's own limit is judged clipped, a slow read-back is
waited for. A setpoint whose new value has not been read back for 5 min, while the read-back is
known and shows another value, raises "confirmation missing" and a repair issue (a warning; an
error where a hand-back stops heating) saying the boiler does not show the plugin's value and what
to check; both clear once the value is read back or control is switched off, and never make the
plugin step aside by themselves (Z4-01, Z4R-01, Z4R2-03).

Two cases of a setpoint's read-back are judged by their own rules (W32, R6.2 and R6.4; the owner,
2026-12-24):

- **A 0 read back** (a gateway or a module reporting nothing, or a reset). It is not judged until
  it has lasted 2 minutes, the time a write needs to show. Until then it uses up no rewrite of
  the day and no count towards a hand-back. At the second step the plugin sends its setpoint and
  its heating enable again, since a gateway that restarted also shows 0. A 0 that lasts 2
  minutes, and the fourth separate 0 within an hour, are judged as any fall-back. (For a short 0,
  the rule "a second untraced fall-back within 60 min counts as another controller" waits for the
  fourth.) Without the fourth-0 rule an automation that writes 0 every minute would never be
  noticed.
- **A warmer value than asked** (a boiler with a lowest water of its own, 10 to 40 °C, shown as
  the setpoint however cool the request). Before such a value is judged as another controller,
  one test is made, only where the read-back is the boiler's own report (EMS-ESP; a picked
  entity), never on the OTGW or ESPHome, whose read-back repeats the plugin's own value. The
  plugin asks once for the read-back plus 2 °C, never above the highest water allowed, and looks
  from 2 minutes on, for at most 5, at the setpoint the boiler reports. If the boiler follows,
  the plugin asks for its own value again: where the earlier value shows, that is the boiler's
  lowest water (a repair says to raise "Lowest water temperature" to it, or to lower the
  boiler's own curve), control goes on, and the accepted read-back may move by at most 2 °C an
  hour, with at most three tests in 24 hours. If the boiler does not follow and shows another
  value, another controller holds it: control steps aside as for any other value held. A boiler
  that keeps its own curve while the plugin sends "off" is probably still taken for another
  controller, and ends control. A read-back above the highest water allowed is never accepted.

| Case | What the read-back shows | Class | Reaction |
|---|---|---|---|
| After an outage (device, gateway or broker unavailable; an ESP, PIC or EMS-ESP restart; `opentherm_gw` reloaded) | back at the baseline, with a trace | lost command | sent again at once; "commands lost" at 3 within 24 h |
| A held target back from unavailable | its restored or initial value, or unknown | lost command | every held value sent again at once; the value it came back with is not judged |
| Held values refreshed | not required | — | sent every 5 min, with no echo required; not a rewrite |
| A single fall-back without a trace | back at the baseline | lost command | as after an outage |
| A second untraced fall-back within 60 min that no send explains | back at the baseline | another controller | the day's one rewrite; the next change within 24 h → step aside |
| Refused from the start | never the plugin's value for more than 120 s after each of the first 3 sends | ignored from the start | not sent again this session; information; the setpoint in the session restored after a step aside from another controller: that controller still (below); the heating switch's "off" or "on", and "off" written as the setpoint itself (EMS-ESP's 0): blocked and handed back (answer O; decision 4 of 0.2.3) |
| The same lower value whatever is sent | a clip | clipped | information; the plugin keeps its own value |
| A foreign value, also while the plugin's value keeps changing or after an unknown read-back at the send | another steady value for 2 steps | another controller | rewritten once; a second change within 24 h → step aside |
| A setpoint read back as 0 | 0 for less than 2 minutes | — | not judged; the setpoint and the enable sent again at the second step; 0 for 2 minutes, or a fourth separate 0 within an hour, judged as a fall-back above |
| A warmer value than asked | the read-back stays above the request | one test | one probe (above): the boiler's lowest water, or another controller |
| A difference in one step only | — | — | not judged until it holds 2 steps; but a fall-back to the value from before the plugin is judged at its first step, by the rows above |
| Read-back unknown or unavailable while writing | unknown | — | nothing judged; "confirmation missing" after 5 min; never a hand-back by itself |
| A hand-back against another controller | its value held for 2 retries (3 where hot water is not known; none judged during a hot-water draw or for 2 min after it), or a two-valued target changed after its hand-back state was read back | — | counts as handed back; no retry |
| A held release not confirmed | the lowest water temperature | — | an alarm at once; the release retried every minute |
| The external-control switch turned off while available | off, with no trace | another controller | step aside at once, without a rewrite |
| The external-control switch off after a device restart | off, after unavailable or unknown | lost command | switched on again |
| The external-control switch never seen on after the plugin turned it on | off | as the two rows above | judged 5 min after the turn-on, as the two rows above (Z4R2-03, K4.3) |
| A hot-water draw | a boiler-state echo goes off | — | not judged during a draw or for 2 min after it |
| The plugin's own lapse (silence over 60 s), an expiring external-control switch's included | another value | — | sent again; not an outside change |
| Changes no read-back can see (the boiler's panel, a lockout, the maker's app) | nothing | — | not an outside change; seen through "no sign the boiler heats" (above; decision 2 of 0.2.3); a fault the boiler reports stops heating (boiler protection) |
| The recognition period | anything | — | the last command restored under decision 3; a read-back not yet showing it is not counted |
| VT's central boiler commanding anything but the helper | — | — | a blocker (two controllers, I12.8), never an outside change |
| R1: a relay out of reach | unavailable, unknown or missing | — | nothing written while unavailable or missing; "relay unreachable" after 5 min; no hand-back |
| R2: a relay back in another state after a power or link loss | the other state, with a trace | lost command | the command again; "commands lost" at 3 within 24 h |
| R2a: a relay found in its declared power-cut state without a trace (or, with "last" or "I don't know" declared, changed while available) | that state | lost command up to 3 within 24 h; the fourth: another controller | the command again; an information warning at 3; the fourth steps aside at once |
| R3: a relay switched while it stayed available | the other state, no trace | another controller | rewritten once; a second change within 24 h → step aside to the rest state, then left alone |
| R4: the periodic check finds a mismatch | not the commanded state | by its trace, as R2, R2a or R3 | as R2, R2a or R3 |
| R5: the relay's own switch-off timer | off after its lapse time | — | "on" again, not counted, where it is a declared timer's lapse — within 60 s of a whole multiple of its length, at most 3×, since the on-period's "on" or the last renewal; any other switch-off is R2a or R3 (decision 6 of 0.2.3); with the timer "I don't know", counted as a restart toward answer N (Z4-02), unless it recurs at the same on-period age of 9 min or more (10 min, a minute's tolerance), which is the relay's own timer (Z4R-02); a shorter regular one keeps counting, and its latch issue names its length (K4.2) |
| R6: a relay that reports no state | nothing | — | blind repeats; "controlled without confirmation"; a manual change is undone at the next repeat |
| R7: the relay never takes the command | never the commanded state for more than 120 s after each of the first 3 sends | ignored from the start | not written again this session; an alarm-level issue; its "off" or "on" ignored: control blocked and the relay handed back (answer O; decision 4 of 0.2.3) |
| R7a: a relay that stops taking the command in the session | not the commanded state over 3 checks running (about 15 min), the command not shown since it was sent — a command it already shows, while it has not switched since, ends nothing (a relay stuck under VT's short pulses; the user, 2026-10-13) | stopped taking commands | an error-level issue; its "off" not taken: control blocked and the relay handed back (decision 6 of 0.2.3) |
| R8: the relay's hand-back | the rest state | — | done once read back; at a step aside written once and then left alone |
| R9: a planned restart | — | — | the rest state at the stop; the last command restored at once at the start |

How control resumes after it stopped:

| Cause | Control resumes |
|---|---|
| An alarm set to hand back (decision 7) | when the user confirms "Restore control" in the repair issue, or switches control off and on — a latch: it survives a restart, shows its cause in one repair issue and never expires on its own |
| Another controller (a step aside) | when the user confirms "Restore control" in the repair issue, or switches control off and on; never by itself |
| A relay found in its declared power-cut state (or, with "last" or "I don't know", changed while available) | the command again (answer D); the fourth within 24 h is another controller: the step-aside latch until off and on (answer N) |
| An internal error | at any change of the user's wish (control off or on); the latch outlives a restart |
| The heating switch's "off" or "on" ignored from the start, or a relay that stops taking "off" | blocked until the user restores control (the repair's button, or off and on; answer O; decisions 4 and 6 of 0.2.3) |
| Any other command ignored from the start | at the next session |
| A lost boiler link | on its own, once the data has been fresh for 60 s (10 min where the loss began within 1 h of the one before) |
| A relay out of reach | the command again when it returns |
| The boiler's own fault | on its own, in the step where every mapped fault reads off, unknown or unavailable |
| Every zone unknown | on its own, when a zone answers again |
| The plugin's own monitor failing | on its own, once it works again, with an information note (answer I) |
| The limit of open valves holding heating off | on its own, once the valves are open enough together |
| The least pause after heating | on its own, when it is over; at once where the user switches it off |
| The limit's lock: a valve cannot be read | on its own, once it can be read and the sum is enough, other valves are open enough, or no such room asks; or when the user goes back to the alarm only in the repair; never because time has passed |
| Only valves held open for the pump call (W9) | on its own, once another room calls or the hold ends and VT calls |
| An alarm with a hand-back reaction already active when control is switched on | blocks control at once; the refusal's text says so |
| A blocker — a missing setting, VT's central boiler not set up or commanding anything but the helper, Home Assistant starting | on its own, once the blocker is gone |

In the thermostat-like mode (later) the boiler runs its own regulation: the curve, ramp,
anti-cycling and flow limit options do not apply; the fixed safeguards do.

Which alarms may hand back (decision 7):

- Always: an internal error; the lost boiler link after 5 min (a relay: an alarm and no
  hand-back); another controller (a step aside); the plugin's own monitor failing for 5 min,
  control resuming by itself once it works again (answer I); the heating switch's "off" or "on"
  ignored from the start of the session, or a relay that stops taking "off" in it, with a blocker
  until the user switches control off and on (answer O; decisions 4 and 6 of
  `docs/en/development/plans/plan-0.2.3.md`).
- Optional, information by default: the boiler ignoring any other write — offered only where a
  thermostat or the boiler's own control takes over, never on the relay path.
- Every other alarm informs. Stopping heating for a boiler fault follows the boiler's own logic
  (boiler protection, above); high pressure and hot flue gas get a notification saying what to do.
  The alarm "Heating locked: a valve cannot be read" informs too: what holds heating off is the limit
  of open valves the user chose, with no hand-back. So do the low-flow alarm and "A held valve did
  not close" (W9): neither touches heating.
- Only a known reading at the alarm level, held for 5 min, counts; unknown values never do. An
  alarm whose input is unknown or cannot be judged holds its state for 60 min, then shows
  unknown. A notification closes after 60 min back in the normal range (provisional).
- An alarm with a hand-back reaction that is already active when control is switched on blocks
  control at once, and the refusal's text says so.
- The allowed reactions are an allow-list in the code: a new alarm informs by default, and a
  stored reaction no longer allowed is neutralised. Every hand-back an alarm causes raises a
  repair issue, and every latch, whatever its cause, the entry's one latch issue, naming its
  cause — at alarm level where the hand-back's effect is "heating stops", else at warning level.
- A **notification** is a Home Assistant repair issue the plugin raises itself (no service
  call), with a translated text that says what happened and what to do; it closes by itself when
  its condition clears. An **alarm** is the plugin's alarm entity, at the levels warning and
  alarm; "information" is an alarm that never changes control.

Options, each with a cautious default and its risks described (temperatures in °C, differences
in K, as stored; shown in Home Assistant's unit, I14.13):

- The helper VT's central boiler switches (**Link with Versatile Thermostat**), required for control
  (I12.8). When to heat — VT's thresholds and its activation delay — is set in VT's central
  boiler, not in the plugin.
- Floor curve ramp (W55; optional, no default, 0.1 to 10 K per minute, in the "Boiler water
  temperature" item, only where a group beside the main curve's has water of its own): how fast
  the water falls after a warmer circuit stops calling. Empty, the ramp. Too high may make the
  boiler cycle; too low keeps the water too warm for longer.
- Ramp: how fast the water temperature may change, up and down, in K per minute, against sudden
  jumps of the burner's power and noise in the pipes (advanced, on the Smart Boiler page, I14.12).
- Decision interval for the water temperature (advanced, on the Smart Boiler page, I14.12).
- VT's two thresholds, optional, in **Link with Versatile Thermostat**: VT's own `number` entities, suggested
  from Home Assistant's entity registry, for the Smart Boiler page's tile only (I14.12).
- The lowest water temperature (decision 2), the highest water temperature, the circuit maximum
  and its alarm temperature and time (decision 10), and, later, the thermostat-like mode's
  bounds. The plugin's
  limits bind only while it controls; after a hand-back or a Home Assistant outage the boiler's or
  the wall thermostat's own maximum holds (§5, the safe hand-back). The write-rate
  guard and the hand-back's retry are fixed, not options.
- Write type of each picked write target — the setpoint entity, the heating switch and the
  external-control switch each declare their own: **expiring** override — repeated every 30 s so
  it does not lapse (risk, if the entity is in fact stored in the boiler's memory: each repeat
  wears it, about 2,900 writes a day); **held** — the device keeps the value; sent on a change,
  after the device returns and every 5 min (risks: see "Nothing is written to the boiler's
  persistent memory" above); **persistent**, or **unknown** (default) — not written: control
  stays off for a setpoint target, and a heating switch is left unused, which blocks control
  (decision 11). Built-in OTGW repeats `CS` every 30 s; its `CH=` is held and sent with each
  `CS` keep-alive.
- A heating on/off read-back: none by default — heating on/off is then shown unconfirmed (risk:
  another controller switching it goes unnoticed). With "gateway with thermostat", the optional
  field "the OpenTherm thermostat's requested control setpoint" tells a lost command from another
  controller; it is refused as the setpoint read-back.
- An age limit per mapped signal (freshness; it goes with its signal), the weather entity's
  included: empty by default —
  automatic, earned by a source seen repeating an unchanged value; 0 none (risk: without a limit
  a frozen source is not caught; with one shorter than the source's reporting interval, control
  stops in steady weather).
- The heating curve's slope and shift, at both levels, on the Smart Boiler page (I14.12): the slope
  1.2, or 0.5 where every room the curve serves is underfloor; the shift 0.
- The reactions decision 7 allows.
- The two boiler-fault signals, the gateway's "Fault indication", the "add water" threshold and
  the high-pressure warning and alarm (none by default).
- What is wired to a gateway's thermostat terminals (decision 1).
- "The boiler has its own room controller" (off by default), on the entity and relay paths only;
  on the relay path it counts only with the rest state "on" (answers F, M).
- The relay's settings (§5 class 3): the "separate contact" tick, its state after a power cut,
  its switch-off timer, whether it reports its state, the repeat interval, the rest state and the
  optional proof that the boiler heats.
- The least pause after heating (off by default) and its length, 3 to 10 minutes (5 when
  switched on).
- The last valves held open, "Keep the last valves open until the pump stops" (off by default; risks:
  §9).
- The limit of open valves, "Start only with enough valves open": "No, alarm only" (at first) or "Yes,
  hold heating and alarm", with the sum a
  start needs, the sum heating stops below, the opening time of a relay's actuator (asked only where
  a room has a relay; VT's activation delay, at most 5 minutes of it, where that is longer) and the wait before the
  stop; the tab "Rooms and limits" with the rooms too small to heat alone (none at first), and "Ignore the
  limits below 7 °C" (on for every room at first); and, at a circuit run by other automation that asks by an entity, "Has its own way for the
  water" and "Its way is open" (risks: above, and principle 12, exception 8).
- Low-flow alarm when every way for the water has been closed while the pump runs: after 3 minutes
  of the burner burning without a break, after 5 minutes from the flame going out or where the flame
  was never known, and after 8 minutes of the whole stretch at the latest. A burn of 3 minutes or more
  that has just ended is told at once. An ordinary pump overrun of up to 5 minutes does not warn; a
  longer one does. It needs a pump-running or CH-active signal; off during hot water, on a boiler that
  heats hot water but has no signal for it, when a bypass or low-loss header is declared, and while a
  circuit run by other automation, ticked as having its own way for the water, asks and its way is not
  read shut. A valve
  counts by its own opening, a room on a relay by its relay. A room that cannot be read does not
  decide: another one that is open clears the warning, and with none open it keeps its state for an
  hour. A thermostat head that gives no opening leaves the warning inactive. It only informs; holding
  heating as well is the limit's choice, above.

Defaults of the safety options and why (each is checked again on real boilers' data):

| Option | Default | Why |
|---|---|---|
| Control | off; may be switched on from the first day; the boiler diagnosis after 7 days of data | control is opt-in; it moves nothing beyond firm bounds, so a wait protects nothing — until it is on, the boiler runs as before (the user's decision, 2026-10-08) |
| Heating curve | slope 1.2, 0.5 where every room the curve serves is underfloor; shift 0 — stored once, at the first save of the control section (I14.12) | the boiler makers' usual starting values (about 1.0–1.5 radiators, 0.3–0.5 underfloor); a wrong curve under-heats or wastes gas, and the circuit's and the boiler's maxima cap the water as always (the owner's decision of 2026-11-30) |
| Emitter type | radiator — unless the circuit lists the zone as underfloor or convectors (I8 F2) | underfloor needs its own highest water temperature; a zone not listed is read as a radiator |
| Lowest / highest water temperature | by the boiler's technology: condensing 20 °C, low-temperature 40 °C, standard none — the manual's value is asked, control blocked until then (the owner's decision of 2026-11-30) / 70 °C where the circuit gives none (its highest water temperature, the curve's former maximum merged in — I8 F2) | the lowest bounds the curve from below — too low, the boiler stops by itself again and again in mild weather and a boiler that does not condense condenses in its flue; too high, warmer water than the rooms need (decision 2). Condensing: Vaillant's VRC 470 defaults its minimum flow to 15 °C (20 °C the plugin's, a little warmer); low-temperature: EU Directive 92/42, Art. 2, runs continuously at 35–40 °C — the upper end; standard: ASHRAE Guideline 36 puts non-condensing plants' lowest supply at 68 °C, and manuals differ, so none is assumed ([literature](literature.md)); 70 °C covers the usual radiator design points and stays under boilers' maximum |
| Ramp | 1 K per minute, up and down | makers ship a ramp off by default and limit only the rise: Siemens RVL482 1–600 K/h against cracking noise in the pipes, Danfoss ECL against load peaks after a setback, Weil-McLain NURO 0.1–2 °F/s against the burner's firing rate overreacting; 1 K/min lies inside Siemens' range and near ASHRAE Guideline 36's largest rise, 3.9 K per 5-min step; the one maker default found is Siemens QAA73.110's, on at 5 K/min for the rise only (pp. 16, 49), and a group that begins to call is served at once, to 2 K below its water (W55); the fall too: the plugin's choice — no maker gives a reason it must be immediate, and the simulator measured 1.27 times the boiler's own starts both ways against 1.46 upward only, with the 30-s hold on VT's "off" before I17.1 (the owner's decision of 2026-11-30) |
| Decision interval | 5 min | VT's default cycle |
| Write type of a picked target | unknown — control stays off until the user declares it expiring or held | the plugin cannot tell the type itself, and a wrong guess wears the boiler's memory |
| "Off" setpoint | 10 °C — used only without a heating switch, which decision 11 blocks; with one, "off" is the switch off and the setpoint stays at the curve's value (OTGW: `CH=0`, `CS` the curve's, never below 8 °C) (Z4-07) | far below any heating value; a low setpoint alone is not "off" (decision 11) |
| Hand-back value (entity) | none — entered with its effect | 0 may mean "no heat" on one device and "own control" on another |
| A timeout hand-back's device timeout | 1 min (1–60), the device's own entered by the user | the release is judged only once it has run, and "hand-back failed" 3 min after it; a longer real timeout gives a false alarm that clears once the release shows (decision 5 of `docs/en/development/plans/plan-0.2.3.md`; provisional) |
| Fallback setpoint | without any reading the last effective outdoor temperature for 1 h, then the last day's mean of the recorded ones (the weather entity's alone while the sensor is left out), held; under 6 h of it recorded, the curve's water at −15 °C (the owner's decision of 2026-11-30, I14.11; no field) | never zero heat; the valves keep rooms from overheating. The hour: no maker holds a reading for hours — a wired fault switches at once (Viessmann, Danfoss ECL, tekmar, Siemens RVL470), a bus value is lost after 5–60 min (Theben EU 1 KNX); the day's mean: Stiebel Eltron EAC 5; −15 °C: the design point, as Buderus Logamatic 4321 and Remeha Tzerra take it, where most makers assume 0 °C ([literature](literature.md)) |
| VT's helper | none — the user picks the helper VT's central boiler switches; control waits for it | the plugin follows VT's decision and never guesses one (I12.8) |
| Keep the last valves open until the pump stops | off | the plugin then closes a room's valve itself, and a crash while it is held can leave the valve open (§9); a house with a bypass or a low-loss header does not need it |
| Start only with enough valves open | No, alarm only | the lock can leave a house cold, in frost too where a room does not lift the limits (W67), so only a user who knows it chooses the hold (principle 12, exception 8); a house with a bypass or a low-loss header does not need it, and the form says so |
| Start from a sum of / Stop below a sum of | 50 % (20–100 %) / 25 % (5 % to the start less 10); steps of 5 | in the simulator this pair ended nearly all burning against nearly shut valves; no maker and no publication gives such a number, as no source turns percent into litres; above 100 % a room calling alone could never start the boiler. Too high: a room calling alone waits long, or for good; too low: little protection. Provisional |
| Opening time of a relay's actuator | 3 min (0–10 min) | thermal actuators open in 3 to 4 minutes, and floor controllers wait mostly 3 (Danfoss TWA-A, Salus PL07, Rehau). Too short: the boiler starts against valves still shut; too long: short calls never count. Provisional |
| Wait before the stop | 10 min where a room has a relay as the limit is switched on, else 2 min (1–15 min); 3 min at most with every valve read and shut | with relays a shorter wait brought many more starts in the simulator; a long one lets the boiler heat on that long after the last valve shuts. Provisional |
| Rooms too small to heat alone | none | a marked room waits for others, for hours on mild days, and gets no heat while they are off; only the user knows which room seldom calls alone |
| Ignore the limits below 7 °C (one switch for each room) | on for every room, the second option that ships on, beside the outdoor cut-off (principle 11) | it only lets a call through that VT or Zone Boiler Demand already makes, from below 7 °C until 9 °C, while the room asks and its own valve is not surely shut; the boiler may then run hot and start often, and no alarm comes between about 5 and 22 %. Frost protection stays with VT either way. Rooms that are always cold, or kept at frost protection, are to be unticked |
| Has its own way for the water | not ticked | the plugin cannot see such a circuit's valve; a wrong tick heats against a shut one |
| Comfort correction — not offered (inert) | off whatever is stored, no field; its limit's default 3 K (0.5–10 K), kept as stored | not offered (the owner's decision of 2026-12-08, §7) |
| Alarm reaction | information; the hand-backs of decision 7 always | another controller is writing — never fight; the plugin stops heating only where the boiler itself stops |
| Circuit-maximum alarm | the circuit's maximum + 5 K, for 10 min (information); on a circuit fed straight from the boiler, hot water with priority not counted | the boiler may overshoot the maximum; the user sees it (decision 10); the hot water does not reach that circuit (2026-10-12) |
| A circuit behind a mixing valve the plugin runs (I28) | its water on a curve of its own, the slope its rooms give (0.5 where all are underfloor, else 1.2, as I14.12) and shift 0 (a fixed temperature has no default: it is asked); drive A, a controller that takes a target; the highest water temperature required, 45 °C offered for a floor; the floor's safety limiter not confirmed — control waits for it | 0.5 is the makers' usual start for underfloor, and a curve follows the weather where one fixed value cannot; A leaves the valve's own loop and safety to its controller; the floor's limit is the user's to judge, and mastic asphalt's 45 °C is the lowest screed limit (DIN 18560-2 with EN 1264-4); EN 1264-4 requires the limiter |
| "Add water" threshold | none | the value comes from the boiler's manual; a wrong default stops nothing but misleads |
| High-pressure warning / alarm | none — entered below the safety valve's rating, read on the valve | ratings differ (often 3 bar in Europe, about 2.1 bar in North America): a default of 2.8 bar would never fire below a 2.1-bar valve (decision 13 of `docs/en/development/plans/plan-0.2.3.md`) |
| Flue gas warning / alarm | 90 / 100 °C on a condensing boiler — for the warning, better the boiler's datasheet flue-gas temperature at full power with 80/60 °C water + 5 K (its text says so); none on a non-condensing one | a healthy condensing boiler's flue gas reaches 77–86 °C at full power with 80/60 °C water (Vaillant ecoTEC plus technical data), so the former 85 °C warned on a sound boiler; plastic flues are class T120 (EN 14471) and a maker's flue limiter trips at 110 °C (Wolf): the alarm at 100 °C still warns in time; a non-condensing boiler runs far hotter (the owner's decision of 2026-11-30; the 5 K is the review's margin, research of 2026-11-30). An entry from before: a stored 85 °C, the old default, moves to 90 °C; a value the user set stays and a fixable repair issue asks for its review, once (`changed_defaults.py`) |
| The boiler's anti-cycling time (advanced, **Boiler**) | none — the starts alarm above 12 in an hour | read in the boiler's installer menu; with it the alarm follows the boiler, 60 ÷ (the time + 2 min) starts an hour, never above 12 — 3 min on most boilers gives 12, Wolf's 7 min 6.7, Vaillant's 20 min 2.7 (makers' manuals); a time longer than the boiler's own gives false alarms (the owner's decision of 2026-11-30) |
| Count the boiler's own pauses (advanced, **Heating**) | off | "Gives no heat" on in the boiler's own pauses helps only SmartPI 1.2.1 or later with hot-water heating and a water sensor; elsewhere it can make rooms colder, and with a buffer or a low-loss header it may tell what is untrue; the plugin cannot see the rooms' algorithm, so the one who knows the house decides (the owner, 2026-12-30) |
| The boiler's ignition tries before a lockout (advanced, **Boiler**, with an ignition counter) | none — the counters' alarm at a rise of 3 in a day | read in the manual: 5 on Ideal, Worcester, Baxi and Remeha boilers, 3 under ANSI Z21.13; with it the alarm comes at one lockout's tries; too many lets a lockout pass unreported (the owner's decision of 2026-11-30) |
| Boiler-fault signals | none | the user maps the boiler's own fault where the integration shows it |
| Thermostat terminals (gateway) | none — required; "I don't know" blocks control | an on/off contact could not heat the house after a crash while "off" (decision 1) |
| "The boiler has its own room controller" | not ticked | without it, VT giving no answer means no heating and an alarm, never a guess (answers F, M) |
| Relay rest state | off | a relay left "on" heats without room control; the notification says when "off" leaves the house without heating |
| Relay settings | "I don't know" — its state report treated as "no" | the cautious reading of each unknown: blind repeats, "maybe on" after a power cut, "may have a timer" |
| Relay repeat interval | 300 s (10–300 s) | renews a relay that may switch itself off, without flooding it |
| Relay "separate contact" tick | not ticked — control does not start without it | a setting stored in the boiler's memory would be worn by every switching (answer G) |
| Restoring control after a step aside | only by the user (the repair's button, or off and on) | the other controller may still be there; the user checks first. Until then a wired thermostat heats by itself, and with a stand-alone gateway nobody asks the boiler for heat |
| Freshness age limit | automatic: none until the source repeats an unchanged value four times, then 5 × its rhythm and at least 2 × its second-largest gap (I13.2), 10–30 min (a signal only shown, such as the boiler's ignition counts, 10 min–12 h; weather 3–12 h) (provisional) | many sources report only on change; an assumed limit on such a source would stop control in steady weather |

Fixed values (S-37) — not options. Each row is either decided (its decision or date named) or
provisional; a row that names no decision — "existing", "reason to confirm" or a reason alone
— is provisional. "Reason to confirm" marks a value whose reason is not recorded yet; every
provisional value is checked again on real boilers' data.

Checked against the literature on 2026-11-26 ([literature](literature.md); step I13): agree — the
curve's form and the radiators' exponent 1.3, "fully open" from 95 %, the most demanding circuit
setting the water, the circuit's cap, the boiler link's loss after 5 min within 10 and its
recovery, the setpoint repeated every 30 s where the override expires, the alarms' hysteresis, the
fallback at the curve's design point, the advice of a VT cycle of at least 10 min. Conventions, not
harm thresholds the literature gives: the starts per hour (6 for the warning, 12 for the alarm), the
10-minute short burn, unstable ignition's 10 burns under a minute a day. The underfloor exponent
1.1 is the floor surface's; the water side is about 1.0 (Olesen 2007): the difference is under 1 K.

Checked again for the control verdict, the boiler diagnosis since I15.3, on 2026-11-30 (the
owner's decision: "we update according to the publications"; [literature](literature.md), "The
boiler diagnosis"): its starts lines and its 10-minute short burn now rest on the US test standard;
the share of short burns gave way to the fuel the starts cost; the load below the boiler's
minimum became information; condensing is judged by fuel; a diagnosis on fewer than 21 days with heating is provisional. The plugin's own,
searched for and not found: the 28-day window, the 3-of-4 rule and the 60 % of the season seen.
The checks that depend on the weather are weighed by outdoor band to a reference season.

Checked for I28 on 2026-12-09, before the build (the owner's rule: the literature decides the
values; [literature](literature.md), "A circuit behind a mixing valve"). Agree: the 5 K mixing
margin, the highest claim setting the boiler's water, the water's rise at once, the valve closed
while its circuit claims nothing and when its sensor is lost, the 0.5 K and once-a-minute writes
of a target, the valve left closed at a hand-back. Changed by the literature: one outdoor mean for
the whole house, not one per curve; the floor's own safety limiter required, not only advised; a
second stage for a valve that does not close; drive A's hand-back capped at the circuit's
maximum; 45 °C offered for a floor; the valve's loop no slower than a few minutes. The plugin's
own, not found in any publication: the claim's hold (30 minutes then, 15 minutes or one cycle since W32), the valve's step bounds, 2 K for 60 s.

| Value | Where | Why |
|---|---|---|
| Frequent starts: the alarm above 12 starts in an hour — with the boiler's anti-cycling time given, above 60 ÷ (that time + 2 min), never above 12; a warning above 6 an hour over 3 h | `core/alarms.py` | 12: the ceiling of the 3-minute anti-cycling time most makers set (Bosch, Buderus, Worcester Bosch, Baxi, Navien), with 2-minute burns; 5 min on Weishaupt, 7 on Wolf, 20 on Vaillant (makers' manuals); never above 12, as a shorter time makes no more starts fine (principle 14); 6 an hour over 3 h: a convention — gas boilers' TPI design value (BRE 2017; EST 2010) and the US trade rule. The owner's decision of 2026-11-30. The limits have no field (I14.14); the anti-cycling time is an optional fact about the boiler |
| Unstable ignition: 3 or more heating burns under a minute in one call for heat — within 15 min of the first where the call is not known — hot-water burns not counted; with the boiler's own counts of unsuccessful starts (OpenTherm ID 113) or of a flame signal too low (ID 114) mapped, instead: the alarm at a rise of 3 or more on either in a day — one lockout's tries, or the boiler's own tries where given — and a warning for a rise on 2 or more of the last 7 days | `core/alarms.py` | boilers lock out after 3 to 5 failed tries (Ideal, Worcester, Baxi, Remeha manuals; 3, then an hour's lockout, under ANSI Z21.13); a boiler logged 4 lockouts in 7 weeks before a delayed ignition blew its flue apart (Technical Safety BC 2021); a combi fires for seconds at a short tap (GASTEC 2009). Weak evidence for the burns' rule: no study names sub-minute burns as an ignition symptom; the 15 min are the plugin's choice. The owner's decision of 2026-11-30. No field since I14.14; the tries are an optional fact about the boiler |
| The fouling warning: flue gas minus return in steady heating burns, the last day against days 4 to 8 before, compared within the band of 10 modulation points best covered in both — a rise of more than 5 K; with the modulation not known, every sample, more than 10 K | `core/alarms.py` | trend the flue gas at a constant firing rate (DOE Steam Tip Sheet #7); power alone moves flue minus return by 10–23 K (Vaillant ecoTEC plus technical data). The owner's decision of 2026-11-30; 5 K provisional; the band's width the plugin's choice — within 10 points power moves the difference by at most about 2.3 K |
| A stop: the boiler resting — the flame off while nothing asks for heat (VT's call off, or the CH setpoint no warmer than the warmest heating room's target) for longer than one room-control period: the longest of VT's longest cycle, 10 min and the boiler's anti-cycling time where given. A flame-off while the call stands is never a stop; with the call unknown, none is judged. A long flame-off under a standing call is not named apart: with water far too cold the boiler waits for its water to cool before it relights, so its length alone cannot tell | `core/stops.py` | the boiler cycles — switches on and off — when the load is below its minimum output (DESNZ, HEM-VAL-05, 2023, p.4), and its own functions end a burn "before the heating demand has been satisfied" (Bennett, Elwell, Oreszczyn, 2019, p.15), so a flame-off under a call is not a rest. Room control (TPI) varies on and off times "within a constant cycle period" (BRE, 2017, p.15), 6 cycles an hour for gas, a 10-min period (BRE, 2017, p.34; Honeywell DT90 datasheet, p.6): while any room asks for some heat, a gap in the call is shorter than one period. Boilers lock the burner after each heating switch-off (Bennett et al., 2019, p.4), Vaillant's for 20 min by default, 2–60 (ecoTEC plus manual, §10.1). No source defines a stop or its time: derived from the TPI period, the owner's choice of 2026-12-06, K4. No source tells a long pause under a call from heat not drawn: the owner's decision of 2026-12-06 |
| Rooms keep calling: a room short from 0.5 K below its setpoint, or at VT's full demand (95 % open), all through 6 h without the boiler resting (a stop, the row above) | `core/stops.py` | 0.5 K: room controllers swing more — a thermostat's dead band 0.5–1 °C (EST 2010), a radiator valve's hysteresis up to 1 K (EN 215), 0.9–1.8 K counted by EN 15316-2 (Seifert et al. 2015); the owner's decision of 2026-11-30. 6 h: the plugin's choice, provisional — no source gives a duration (searched: EN 12831's reheat tables, paid; Siemens and Honeywell optimum start, no limit; Heatmiser's FAQ, 3 h for most homes; EST 2010; BBRI 2022) |
| The short burn: under 10 minutes | `core/metrics.py` | the US test standard's boiler on-time, 9.7 min at the season's mean load (ASHRAE 103, NISTIR 6913 p. 7); TPI needs at least 10 min (GASTEC for EST 2010 p. 63). Shown beside the fuel lost to starts, no longer a problem of its own (2026-11-30). No field since I14.14 |
| The condensing return: 55 °C for natural gas or an unsaid fuel, 51 °C for LPG, 47 °C for fuel oil | `core/metrics.py` | the fuel's water dew point: 55.6 / 51.4 / 47.0 °C with no excess air (Bosch); 130 / 125 / 115 °F, 54.4 / 51.7 / 46.1 °C (Arena 2013); about 55 °C for gas (BEIS 2022 p. 15). A fuel not said takes gas's line, the cautious one: it reads an LPG boiler's share high, never low — LPG is its own heat source since 2026-11-30, and an entry that said "gas" keeps 55 °C; an electric boiler burns nothing and is stored as not condensing, so none is judged; underfloor loops change nothing — the dew point is the flue gas's, and the return judged the boiler's, every circuit mixed. No field since I14.14 |
| The boiler diagnosis: 7 days of data first, then the latest 28 days with data, with or without control (I15.3); provisional until 21 days with heating in them | `config.py`, `core/diagnosis.py` | 7: a week of weather; 21: the government's blind trial of heat-loss meters (7 days scattered ±33 %, 21 days 15–28 %, TEST 2022 p. 92) and the three weeks of IEA EBC Annex 71 (2026-11-30); 28: the plugin's choice, four weeks — no publication sets a window (searched: ASHRAE Guideline 14, IPMVP, TEST, the SMETER guide, Landry et al. 2016, Annex 71), provisional. The checks that depend on the weather are weighed by outdoor band to a reference season (the next row). No field since I14.14 |
| The diagnosis's outdoor bands: 5 K, each heating burn in the band of the outdoor temperature at its start; each band weighed by the hours a reference season holds in it — the Ecodesign average season until the kept days reach back 52 weeks, then the house's own year up to 15 °C — a band beyond it counted as its nearest end; bands with no heating left out, their share of the season shown as not seen yet; the starts, the start loss, the condensing share, the mean return and the load weighed so; firm from 60 % of the season's weight seen | `core/season.py`, `core/daily.py` | the owner's decision of 2026-11-30: field studies judge a season or re-weight by outdoor bin (Landry et al. 2016: 5 °F bins weighted by a typical year's hours; Butcher 2004: the season by degree-hours); the average season: Reg. 811/2013, Annex VII, Table 12, 4,910 hours from −10 to +15 °C; 5 K: the monitor's own outdoor bins; 60 %: the plugin's choice — no publication sets how much of a season a diagnosis must have seen (searched: ASHRAE Guideline 14, IPMVP, TEST, the SMETER guide, Landry et al. 2016, Annex 71) — about the two middle bands, 0 to 9 °C, 65 % of the average season |
| Unstable ignition: more than 10 burns under a minute in a day, hot-water burns not counted; with the boiler's own counts of unsuccessful starts (OpenTherm ID 113) or of a flame signal too low (ID 114) mapped, more than 2 on either in a day | `core/alarms.py` | a combi's short draw at a tap lost no flame; the boiler's counts are its own evidence, judged by their rise, a reset counting nothing; 2 a day provisional (no harm level found). No field since I14.14 |
| The diagnosis's starts per hour with heating: few up to 1.5, frequent above 3, in between information | `core/diagnosis.py` | ASHRAE 103: a boiler at 2 cycles an hour at most, 1.4 at the season's mean load (NISTIR 6913 pp. 4, 7), 1.3 on average (DOE 1997); 3 is 1.5 times the test's maximum and under the UK field's median of about 4 (Bennett et al. 2019) — 2026-11-30 |
| The fuel lost to starts: 3.2 s of the boiler's full input per start, over the burn and its 17 s of light-up — the burn counted at the burner's share of the boiler's highest output where the modulation and both outputs are known, else at full rate, which gives the lower figure; a problem from 1 % | `core/metrics.py`, `core/diagnosis.py` | the EST/GASTEC field trial's model (2009, Appendix B p. 89, Table 3 p. 18; for an 80/60 circuit, so on the high side); 1 %, a mean burn of about 5 min at full rate: the plugin's choice from what a controls upgrade gains (Olson and Schoenbauer 2018 p. 8: 1.9 %; control classes 1–4 %, BRE 2017 p. 26). It replaced "more than half the burns under 10 min", which no publication sets (2026-11-30) |
| Condensing: little below 50 % of heating burn time; good from 90 % for natural gas or a fuel not said, 85 % for LPG, 75 % for oil; in between information; the mean return during heating burns and the condensing return shown beside | `core/diagnosis.py` | 50 %: the return below the dew point "for the majority of the year" (BEIS 2022 p. 15); the goals about 6 points under what outdoor reset reached — 96 / 90 / 80 % (Butcher 2004) — and under the 96 % of optimised systems (Arena 2012); the mean return, as SAP 10.2 rates a boiler's efficiency (Tables D1–D3) — 2026-11-30 |
| The load below the boiler's minimum: often from 30 % of heating time — information, a problem where the boiler's lowest output is half the design load or more, or the boiler cycles fast (frequent starts, or 1 % lost to starts); between 10 and 30 % information; rarely below 10 %; judged over every kept day's outdoor temperatures, weighed by band to the reference season; shown with the outdoor temperature above which the house needs less than that output, the output, and the mean burn | `core/diagnosis.py`, `core/daily.py` | 30 %: a minimum of about 0.3 times the design load over the Ecodesign reference seasons (Reg. 811/2013, 813/2013, derived), where the sources put the onset of a problem; 0.5: a plant size ratio above 3 at a 1:6 turndown, where oversizing costs 6–9 % (Bennett and Elwell 2020); fast cycles: HEM-VAL-05, whose large losses came with them; 10 %: about 0.15 times the design load (derived); every kept day, as one month can differ from the season by a factor of 2 — 2026-11-30 |
| Control step 10 s | `const.py` | heating follows VT's decision at once |
| Keep-alive 30 s | `control_config.py` | OTGW needs `CS` at least once a minute |
| Lowest OTGW `CS` 8 °C | `transport/writers.py` | below 8 °C an override never lapses |
| Confirmation timeout 120 s; tolerance 0.5 K — also a deadband on the curve's small changes, which keeps the starts down (the simulation: x1.20 at +8 °C with it, x1.36 without); a bound the water is held at (the lowest or highest water, a circuit's maximum or need, the boiler's maximum) is written exactly once the ramp has reached it, beyond 0.05 K (F14, J4 of 2026-10-14) | `core/guards.py`, `core/loop.py` | provisional (reason to confirm) |
| Write interval at least 5 s | `core/guards.py` | one write per step |
| The plugin's own lapse after 60 s of silence | `core/guards.py` | an OTGW override lapses after about a minute |
| Rewrite window 24 h | `core/guards.py` | decided 2026-09-25 |
| Hand-back retry 60 s | `control.py` | existing |
| Lost link: 5 min stale within 10 min; back after 60 s fresh, after 10 min following a second loss within an hour (I13.2) | `core/controller.py` | 5 min decided 2026-09-25; window and recovery provisional |
| VT's "off" followed once it has lasted the hold (the next row); "on" at once (I12.23, I17.1); at once where VT holds every room off by its central mode, "Stopped"; this hold and the one through VT's activation delay only while heat flows — the flame burning without hot water —, by time while the flame is not known (I26.1) | `core/controller.py` | provisional: the hold, the user's decision of 2026-11-28, from the literature; 2 minutes, the owner's decision of 2026-12-03, after J4 on `qas` 9924a54 — at VT's 15-minute cycle 75 of VT's offs lasted 30 s or more and 67 of them stopped the burner after a 30-s hold, 59 of those within 2 minutes; the rooms' thermal valve actuators take 2–4 minutes to close anyway; "Stopped" at once, the owner's decision of 2026-12-07, after J4 on `qas` e31cbda asked: it is no cycle's boundary; only while heat flows, the owner's decision of 2026-12-09: a call of a few seconds that ended before the burner lit was held into a start |
| The hold's length from the installation's data (I26.2): 120 s by default, with fewer than 20 samples or VT's activation delay not known; samples, each VT "off" of the last 7 days at which heat flowed, its return the helper's next "on" less VT's delay, counted within 180 s; returns in at least 1 in 3 of the samples: their 80th percentile, rounded up to 10 s, within 30–180 s; fewer: 0 s where VT has an activation delay, 30 s where it has none; worked out at the start and once a day, moving at most 30 s a day; an "off" within 10 s after a hold of the plugin's own began is its own (`HOLD_BEFORE_S`), and a hold after VT's "off" counts as a return only after 30 s in which the plugin neither heated nor held wanted heat (`QUIET_LEAST_S`) | `core/off_hold.py`, `core/history.py`, `control.py` | the owner's decision of 2026-12-09: the hold pays only where the rooms call again within it, and where VT's activation delay is as long as the hold they cannot, so one length does not suit every installation. 120 s: the hold before (I17.1); 1 in 3 of the samples: the owner's decision of 2026-12-09; 20 samples, 7 days, 180 s, 30 s, the 80th percentile, 10 s and 30 s a day: the plugin's choice, provisional; the 10 s and 30 s of the plugin's own holds (W61): the plugin's choice, provisional, the second so that a hold which begins as the burn ends is not read as the rooms calling again |
| Heating the plugin applied goes on while VT waits its activation delay, the hold of VT's "off" ending only into it: until VT's "on", at most VT's delay as configured — no more than 600 s — and 30 s from VT's announcement of the wait; nothing held with the delay 0 or not known (I23), nor while no heat flows (I26.1) | `core/controller.py` | the hold, the owner's decision of 2026-12-08, after a Home Assistant restart while the boiler heated gave one extra burner start: VT waits its delay at every switch-on, so a gap between two calls is never shorter than the delay, and the 2-minute hold almost never covered one; the delay lets slow valves open before the boiler starts, and while it heats waiting gains nothing. 30 s: the plugin's choice, provisional — Home Assistant's event loop, where VT's timer and its command run, lags under load, most at a start, and the plugin sees VT's "on" at its next step; a quarter of a usual 120-s delay, and the most heating the hold adds where VT does not heat at the delay's end — up to VT 12.0.0 VT decides so at its end; 12.1.0 cancels the delay as the rooms stop calling, with no word to the plugin, and begins a fresh one, announced anew, once they call again. 600 s: VT's own range for the delay (VT 12.0.0 and 12.1.1 `config_schema.py`) |
| Outdoor hold 1 h; then the mean of the last 24 h recorded, from 6 h of them; outdoor time constant 3 h, 12 h where any room of the house has underfloor heating — one value for the house, which every curve reads (I13.8, I28.2) | `core/curve.py`, `control_config.py` (`house_emitters`) | the hold: the owner's decision of 2026-11-30 — no maker holds a reading for hours (Viessmann, Danfoss ECL, tekmar, Siemens RVL470 switch at once; Theben EU 1 KNX declares a bus value lost after 5–60 min); the mean: the owner's answer of I14.11, as Stiebel Eltron's EAC 5 stores a daily value; one value for the house: the makers damp once, for the building, never by emitter (Siemens RVS46 line 6110 and LMS14, Viessmann Vitotronic 200-H coding 90, Buderus RC310 "Dämpfung"; I28.2, 2026-12-09); the time constants: provisional (3 h: Buderus RC310's default acts "within three hours", the only maker reference, Open after 0.2.2, #27; 12 h: concrete floors make a building slow, Kull et al. 2020, and the makers' building time constants are 10–20 h for most buildings, Siemens RVS46 and LMS14, 15–21 h by default — 12 h in the lower part, as a longer mean keeps the water up longer through a mild spell) |
| The ramp works both ways: the water's fall at its rate as its rise (the fall after a warmer group at the rate of "Floor curve ramp" where it is set, W55); skipped for installation caps — to the cap only where the last setpoint is above it —, for the first setpoint of a session and where no ramp is set (S-23) | `core/controller.py` | the plugin's choice (the owner's decision of 2026-11-30): makers limit only the rise — Siemens RVL482 against cracking noise, Danfoss ECL against load peaks, Weil-McLain NURO against the firing rate overreacting — and none gives a reason the fall must be immediate; the simulator measured 1.27 times the boiler's own starts with the ramp both ways against 1.46 upward only (comfort correction on, daily swing at −5 °C; with the 30-s hold on VT's "off" before I17.1) |
| Stuck sensor: one value held 12 h while the weather moves 3 K or more — a weather value held under 1 min from the sensor's change left out (F32, the owner's decision of 2026-12-07: both changing at one moment is not the weather moving); deviation 6 K over at least 2 h of overlap | `core/signal_check.py` | provisional (reason to confirm) |
| Flow and return swapped, a warning (I19.11): the return more than 5 K above the flow for over 1 h of the last day's heating burns, without the flow more than 5 K above it in between; a burn's first 10 min, hot water and 2 min after it not judged | `core/plausibility.py` | 5 K: beyond two boiler sensors of ±2 °C (Bennett, Elwell, Oreszczyn 2019; Buderus: ±3 % at 25 °C); 2 min: the plugin's quiet time after a draw; 10 min: its 3 min to a steady heating burn, widened for a boiler with much water; 1 h: six times that. The plugin's own choice, on the cautious side |
| An indoor sensor picked as outdoor, a warning (I19.11): over a day known for 90 % of it, the outdoor sensor within 3 K of the rooms' mean and at or above 15.5 °C for 95 % of the time, while the house called for heat 6 h — or, with the weather entity known as long, its mean more than 6 K away | `core/plausibility.py` | 3 K: heated rooms' design temperatures 2 K either side of their span's middle (IES VE Table 12) plus the thermometers; 15.5 °C: the UK degree-day base, above which no heating is needed (Carbon Trust CTG004); 95 %: an airing of 5–10 min two or three times a day (Umweltbundesamt); 90 %: the plugin's share for a usable period; 6 K: its deviation from the weather (above); 6 h: a quarter of the day, the plugin's choice |
| Comfort correction — not offered (inert): its limit 3 K by default; 30 min per K at the fastest; 3 h at the edge; 1 K over stops the rise; satisfied below 70 %; short by 0.3 K, after 2 VT cycles and 60 min; 1 K per 4 cycles of the slowest room; a cycle not known counts 15 min; at most 3 K a day; the trim at most 3 K, 2 h per K at the fastest, 3 K a day; extreme weather below the design outdoor temperature or faster than 2 K per hour | `core/controller.py`, `core/comfort_rules.py` | not offered (the owner's decision of 2026-12-08, §7) |
| Long burn without warming: a run of 3 h, the flame's gaps up to 30 min kept; a room rising under 0.2 K is not warming; the water has reached its setpoint when the flow, at some moment of the last 30 min, is under it by at most 1 K or above it, the burner stopping or not (J4's F15: a boiler at its minimum above a setpoint too low; the user's note of 2026-11-22: the boiler's own hysteresis and delays); 90 % is high modulation, with the flame on throughout for the power limit; every room 0.3 K over for 1 h is too hot; 30-min averages | `core/long_run.py` | the gaps decided at K4 (the user, 2026-11-17, J4's F10: a boiler cycling at its minimum with the rooms short is the same case); the rest provisional (G11 E) |
| Readings meet a threshold within 0.005 K: a rise of 0.2 K from 19.0 to 19.2 is 0.2, a deficit of 0.3 K as read is 0.3 | `core/readings.py` | I16.1: readings come in steps of 0.1 K, which binary floating point cannot hold (19.2 − 19.0 is 0.19999…); half of 0.01 K is far above the rounding and below any real step. The plugin's own choice. So a room exactly 0.3 K under its target is still short, not back |
| Long burn without warming, put right (I16.1): a run ends at a flame-off while nothing asks for heat (VT's central boiler not calling, or the CH setpoint no warmer than the warmest target), whatever its length; runs are counted once each; samples taken while the tank charges or the setpoint asks for no heat are left out; a room whose target was raised is left out until it reaches it or its window has passed | `core/long_run.py` | the owner's decisions of 2026-12-01 (`docs/en/development/plans/plan-i16-long-burn.md`, 1), from the analysis of three runs of his installation that were a rounding error, a neighbour's window and a slow floor. The plugin's own choice |
| Long burn: an underfloor room is judged over 6 h, a radiator room over 3 h | `core/long_run.py` | the plugin's own choice, provisional: a floor answers slowly (I13.8's sources: 1.9 to 94 h, Kull et al. 2017). A longer window, not a rate: readings come in steps of 0.1 K, too coarse to read a rate over a few hours |
| "Water too cool" needs more than one room short and not warming, or more than half of the rooms judged; one room alone is named "one room not warming" (the reason `room_not_warming`): check its emitter, valve or window | `core/long_run.py` | the owner's decision 3 of 2026-12-01. "More than half": the share `core.controller._most_short` holds; the plugin's own choice |
| A window open longer than 10 min in any room judged pauses "water too cool"; a short airing does not | `core/long_run.py` | Umweltbundesamt's airing advice: about 5 min in cold weather, 5–10 min for a bedroom, a kitchen or a bathroom ([literature](literature.md), "Airing and windows"). The plugin's reading of it: beyond the longest, it is no ordinary airing |
| After a window closes, the room is left out, and the pause holds, until it is back near its temperature from before — at most 1 h for a radiator room, 6 h for an underfloor room | `core/long_run.py` | a floor answers slowly: a cooled room over a conventional screed floor reached 22 °C after about 4.6 h with water of 35 °C and about 2 h with 55 °C (Klemke et al. 2016, Fig. 4), and 6 h covers both; floors with embedded pipes take 1 to 9 h to reach 95 % of their response (Ning et al. 2017) — [literature](literature.md), "Airing and windows". The value within that range is the plugin's own choice. "Back" is less than 0.3 K under it |
| A room that fell short while another room's window is open, or within its hold, is tagged "perhaps a neighbour's window" and does not count towards "water too cool" until that hold ends | `core/long_run.py` | the owner's decision 2 of 2026-12-01: the plugin does not know which rooms affect which. The plugin's own choice |
| One cause per long burn (I20.3): the cause named holds for the run; another replaces it only once the rule has found it for 30 min without a break — the timer starts again whenever the cause named comes back; the first cause of a run is named at once, and the rule finding nothing, or the run's end, ends it at once (no source gives a delay before an alarm clears) | `core/long_run.py` | ASHRAE Guideline 36, addendum y, §5.21.11: a fault condition must persist 30 min by default before it is reported, "to suppress false alarms"; Siemens, ISA-18.2 white paper (2021), p. 8: an off-delay turns a chattering alarm into one ([literature](literature.md)) |
| A room's thermometer is quiet once VT's last measurement is older than that thermostat's safety delay in VT, 60 min where none is set (I19.5); the long burn's why names it with its age, and nothing else changes (I20.7) | `core/quiet_thermometer.py` | no publication gives a time after which a steady room's sensor is suspect: the user's own VT setting, VT's own default where there is none (VT 10.6.5 `config_schema.py`) |
| Frequent starts by trigger: a start is "VT called" when VT's call came at most 5 min before the flame, "after hot water" when hot water ran at most 5 min before it, "lit again" when the call held through the pause — while control ran and heated, VT's "off" shorter than the hold's default, 2 min, does not break the call (I17.1); with the boiler's anti-cycling time given, that time + 2 min, never under 5 min; for the rooms' call, VT's activation delay added | `core/starts.py` | 5 min: the plugin's choice — a boiler waits out its anti-cycling time after a burn (3 min with most makers, the alarm's own figure) and then needs the control's write, the fan's purge and the ignition (2 min). VT waits its activation delay before it switches its helper (VT 10.6.5 `feature_central_boiler_manager.py` 255–256). Provisional |
| Frequent starts' cause: a call shorter than 10 min is short (the monitor's short burn); "few rooms" is 1 or 2; a trigger with more than half of the starts dominates | `core/starts.py` | 10 min: the monitor's short burn, whose source the diagnosis rows above give. "One or few" rooms are the owner's words (decision 5 of 2026-12-01); 2 and "more than half" are the plugin's own choice |
| The zones that cannot call the boiler alone: each zone's answer ("yes", "from X %", "above X %", "never") from VT's two thresholds, its configured power and its devices; full demand is 95 % open; the wait is its time at full demand while VT's helper is off, over 24 h and 7 days | `core/zone_call.py` | VT 10.6.5's own rule (`feature_central_boiler_manager.py` 234, 514–538; `sensor.py`; `feature_power_manager.py`): it calls when the count of active devices reaches the device threshold or the summed power reaches the power threshold, each compared with `>=`, a threshold of 0 off. 95 % is the plugin's one meaning of full demand (`core/readings.py`). Information only |
| What the why keeps: at most 20 facts, 24 rooms, 24 starts, 8 facts a row, texts of 64 characters, on the newest 100 journal entries; taken at the event only | `core/why.py`, `core/journal.py` | the plugin's own choice: some 4 KB an entry at most, so the journal's store stays small whatever the house |
| The least pause after heating: 3 to 10 minutes, 5 when switched on; off by default | `core/least_times.py` | the plugin's own, provisional: most makers' own waits after a burn are 2.5 to 5 minutes from the factory ([literature](literature.md)); the top lets fan convectors, which cool in minutes, stay bearable; no number of starts saved is promised |
| Where VT's data is read for these analyses | `vtherm_link.py` | each zone's load from its thermostat's `entry_infos` (device power and unit, entities driven, type, auto regulation mode, minimal activation delay, the central boiler's activation delay); VT's two thresholds from the `number` entities the user picks (I14.12), the one exception to "VT's data only through `vtherm_api`" (the owner, 2026-12-01), for the analyses and the advice, never for control; the window sensor from Home Assistant, as the user's own device. `vtherm_api` 0.13.1 has neither the thresholds nor a window state |
| A zone takes heat above 5 % open, saturated at 95 % — for the learning, the alarms and the history; whether a zone calls follows VT's rule instead (above 0, 2026-10-14) | `core/readings.py` | existing |
| Heat available: the flow 2 K above the return, or 3 K above the room without a return; 1 K hysteresis | `core/heat.py` | provisional (I8, decision C1) |
| Plausible room reading −30 to 45 °C, one rule for every room reading | `core/limits.py` | a narrower range would hide a cold room from the alarm "handed back in frost" and the critical zone (S-06; provisional) |
| Low-flow alarm after 3 min of the burner burning without a break (`LOW_FLOW_BURNING_S`), 5 min from the flame going out or with the flame never known (`LOW_FLOW_HOLD_S`), 8 min of the whole stretch at the latest (`LOW_FLOW_LONGEST_S`); once given, it stays to the end of the stretch | `core/alarms.py`, `core/water_path.py` | decided (the owner, 2027-01-01; 5 min, and 10 with the flame out, before): 3 min, as the plugin's own hold of VT's "off" lasts 3 min at most and a thermal actuator takes about 3 to shut; 5 min, the makers' commonest pump overrun (Vaillant, Worcester, Buderus); 8 min, the two together, so that a flame that comes and goes cannot put it off for good. In a trial on 24 simulated houses 0.1 warnings a day while burning and 0.6 with the flame out; reads each valve's own opening and each relay's state |
| The limit of open valves: a valve at or below 5 % counts shut; at most 5 min of VT's activation delay count as an actuator's opening time; the form advises a wait of at least that time + 7 min with relays, 10 to 15 min; after a start the wait before the stop begins once every device was read, at the latest after 10 min; with every device read and shut without a break it holds after 3 min, where the set wait is longer (`SHUT_HOLD_S`) | `core/valve_guard.py` | W61, the plugin's own, provisional: 3 min, the low-flow alarm's, so that the hold never comes later than the warning; 5 %, the low-flow alarm's limit — no source gives one, and users saw valves that pass no water up to 11–22 %; 5 min, about the longest opening time found; 7 min, what the start values leave between the two (10 and 3); 10 min, the recognition period's |
| The lock's alarm after 2 min of the lock, not before 10 min after a start; cleared after 2 min with everything it names readable, or 10 min without the lock; the warning for an opening lost after 10 min; the one for rooms held after 1 h without heat, 1 K or more short or the temperature not trusted | `core/valve_watch.py` | W61, the plugin's own, provisional: a head or a relay that comes and goes with each cycle gives one alarm, not one a cycle |
| Near freezing: a room lifts the limits from a reading below 7 °C (`FROST_BELOW`) until one of 9 °C or more (`FROST_RELEASE`); with no real reading what was known stays for 1 h (`UNKNOWN_HOLD_S`), then the room is not near freezing; a valve at 5 % or less counts as shut (`SHUT_PCT`) | `core/near_freezing.py`, `core/alarms.py`, `core/valve_guard.py` | W67, all provisional: 7 °C, the owner's (2027-01-01), as VT's frost preset stands there by default; the 9 °C keeps the limits from coming and going with the thermometer's last digit; the hour is the plugin's own, as elsewhere for a lost reading |
| Rooms too small to heat alone: the cap itself, and the journal tells their hold after 30 min (`SMALL_ROOMS_TOLD_S`) | `core/small_rooms.py`, `core/journal.py` | W66, provisional, the plugin's own: a marked relay calls and stops with each VT cycle, and would fill the journal |
| VT's activation delay counts as the same gap in heat where it begins within 60 s of the end of a hold | `control.py` (`HOLD_BRIDGE_S`) | W61, the plugin's own, provisional |
| A hold in the analyses: a day on which wanted heat was held for over 6 h in all is left out of the heat-loss fit; a burn counts as ended by a hold that began in it at most 2 min before the flame went out, or 10 s after; a start belongs to a hold of 2 min or more; the journal tells a hold after 2 min, at most 24 a day | `core/building.py`, `core/history.py`, `core/starts.py`, `core/journal.py` | W61, the plugin's own, provisional: leaving out each day with a short hold would leave no fit |
| A valve held open for the pump (W9), its end: the pump read off for 60 s (`PUMP_OFF_S`); without a believed pump signal 5 min (`OVERRUN_UNKNOWN_S`) after the later of the plugin's stop and the flame going out; 20 min after heating stopped at the latest (`AFTER_HEATING_S`); the room more than 1 K (`WARM_K`) above its highest setpoint of the last 30 min (`SETPOINT_KEPT_S`); control silent for 60 s (`SILENT_S`) | `core/valve_hold.py`, `valve_writer.py` | the plugin's own, provisional (K4): 5 min, the makers' commonest pump overrun; 20 min, above the longest overrun found, about 15 min (ATAG, a user's report; [literature](literature.md)) |
| A held valve's closing: VT is told 2 min more than the hold (`CLOSE_S`); read back after 60 s (`READ_BACK_S`); written again 1, 2, 5 and 10 min after the first writing (`CLOSE_AGAIN_S`), then every 30 min (`CLOSE_EVERY_S`); closed within the valve's step or 2 points (`TOLERANCE_PCT`); the alarm 10 min after the first writing (`STUCK_S`); a valve gone from Home Assistant no longer looked after once 10 min have passed (`GONE_S`); one told as maybe left open read again after 2 min (`LOOK_AGAIN_S`) | `core/valve_hold.py`, `valve_writer.py` | the plugin's own, provisional (K4): a radio valve may miss a command, and a valve that never answers is not written to all the time |
| A held valve after a crash: no share told by VT counts as "wants it shut" after the longer of 5 min (`SHARE_WAIT_S`) and the room's cycle, 4 h at most (`CYCLE_MAX_S`), plus a minute (`CYCLE_MARGIN_S`) | `core/valve_hold.py` | the plugin's own, provisional (K4): VT tells the share at each cycle's start |
| The valve writer's own times: a step every 10 s (`TICK`); the note stored within 2 s, else VT closes (`STORE_S`); one writing 8 s at most (`WRITE_S`), under the 10 s VT waits; all closings at a stop within 5 s (`STOP_S`); its store written 1 s after a change (`SAVE_S`) | `valve_writer.py` | the plugin's own, provisional (K4) |
| Recognition period at most 10 min; grace 10 min | `core/zone_watch.py` | decided (decision 3) |
| Relay out of reach 5 min | control | decided |
| Untraced fall-back window 60 min; a send explains a fall-back within 120 s of a new value, the one rewrite never | guards | decided (answer E; the rewrite, 2026-10-13) |
| A relay in its declared power-cut state: warning at 3 within 24 h, the fourth steps aside | control | decided (answers D, N) |
| The plugin's own monitor failing: hand-back after 5 min | control | decided (answer I) |
| "Off" at least 1 K below the lowest water temperature; refused within 0.5 K of an "own control" hand-back value | limits | decided (P-43, S-49) |
| Relay check 5 min; blind repeats every repeat interval; a declared timer's lapse within 60 s of a whole multiple of it, at most 3×, renewal every min(timer ÷ 2, repeat interval); a relay that stops taking commands: 3 checks running (about 15 min) | `core/relay.py` (decision 6 of 0.2.3) | provisional |
| Held values resent every 5 min; the OTGW's `CH=` with every `CS` keep-alive (30 s) | control | provisional; `CH=` lives in the PIC's memory, and an untraced PIC reset would otherwise lose "off" for up to 5 min |
| "Commands lost" at 3 within 24 h, cleared after 24 h without a loss; trace window 5 min | guards | provisional |
| A difference judged after 2 steps (20 s) | guards | provisional |
| Ignored from the start: never shown for more than 120 s after each of the first 3 sends | guards | provisional |
| Clipped: one lower value within 0.5 K across at least 2 sent values at least 1 K apart | guards | provisional |
| "Confirmation missing" after 5 min | guards | provisional |
| A boiler-state echo not judged within 2 min of a draw | guards | provisional |
| A hand-back taken by another controller after 2 retries (3 where hot water is not known) | hand-back | provisional |
| An alarm level counts once held 5 min; a notification closes after 60 min in range; an unknown input held 60 min, then unknown | alarms | provisional |
| A boiler fault stops heating after 5 min on | control | provisional |
| Wall-thermostat warning below 18 °C | monitor | the WHO's lowest indoor temperature in the cold season (WHO Housing and health guidelines 2018, ch. 4); the owner's decision of 2026-11-30 |
| A timeout hand-back released within 0.5 K of the baseline, or 0.5 K away from both the plugin's last value and the lowest; "hand-back failed" 3 min after the device's timeout (asked in the form) | hand-back | provisional (S-20; decision 5 of `docs/en/development/plans/plan-0.2.3.md`) |
| A relay's proof-of-heat window 30 min after "on" | control | longer than a common 20-min restart lockout; provisional |
| "No sign the boiler heats" on the water-temperature paths: 30 min running of heating commanded while a zone calls, the flame known off (or, with it unknown, no 5-K rise of the flow) | control (decision 2 of 0.2.3) | longer than a common 20-min restart lockout, as the relay's window; provisional |
| "Fine" only with at least 3 of 4 checks made (2 of 3 for a non-condensing boiler) | boiler diagnosis | provisional (S-32): the plugin's choice — no publication sets one (searched: ASHRAE Guideline 14, IPMVP, TEST, the SMETER guide, Landry et al. 2016, Annex 71) |
| "Handed back in frost" below 5 °C, cleared at 7 °C — the values the frost options had by default, fixed since I12.10 | `core/limits.py` | provisional (S-57) |
| The lowest-water-temperature suggestion: one 2 K step, the judged band's upper edge, below the caps | monitor | provisional |
| J4's starts criterion: over 24 h at +8 °C and at −5 °C, each with a ±3 K daily outdoor swing, at most the boiler's own regulation's starts per hour × 1.10, or at most 6 starts an hour with a median burn of at least 10 min, with each room's mean temperature at most 0.3 K below its mean under that regulation (comfort parity); with VT's default 5-min TPI cycle the test carrying the swing stays a strict xfail, with a 15-min cycle it passes | acceptance | decided at K4 (the user, 2026-11-17): the literature measures cycling in absolute terms — 6 cycles an hour for gas boilers, burns under 10 min (S-15; decision 8 of `docs/en/development/plans/plan-0.2.3.md`) |
| VT zones switched on and off (over_switch) in cycles under 10 min for gas (and any other or unsaid source), 20 min for oil, named in a warning while control is configured (`zone_cycle_short`), which suggests VT's minimal activation of at least 60 s for gas, 240 s for oil | `core/metrics.py`, `coordinator.py` | decided at K4 (the user, 2026-11-17): each gap between their pulses stops the burner; by the fuel since the owner's decision of 2026-11-30: Honeywell DT90 (p. 6) gives gas boilers 6 cycles an hour with 1 min minimum on and off, oil boilers 3 an hour with 4 min; BRE 2017 takes 6 an hour for gas; the boilers' own restart locks are 7 min (Wolf), 10 (Bosch, Buderus) and 20 (Vaillant) by default ([literature](literature.md)) |
| The wait for a late report: 60 s at the start; at the stop the whole hand-back within 15 s, each write capped at 3 s, the read-back wait min(10 s, the time left) | hand-back | Home Assistant gives all shutdown jobs 20 s together (Q3.3); an OTGW over its firmware's MQTT showed the hand-back 3.1–5.2 s after the stop began, so 5 s missed it at 3 of 7 Home Assistant stops (2026-12-13); an ESPHome device reports within about 60 s of a start, up to about 74 s without mDNS — 90 s the alternative (Q3.5); provisional |
| The last command saved at once on a move of 1.0 K | control state (V3) | provisional (reason to confirm) |
| An OTGW release window of 60 s | hand-back (V4) | provisional (reason to confirm) |
| A held release's alarm after 10 s; taken by another after 2 checks 60 s apart (3 over 120 s with hot water unknown, none within 120 s of a draw) | hand-back (V5) | provisional (reason to confirm) |
| The monitor failing: 300 s within 600 s; control resuming after 60 s without a failed refresh | control (V6) | 300 s decided (answer I); the rest provisional |
| The "blocker stopped heating" issue after 60 s | control (V7) | provisional (reason to confirm) |
| A joint fall-back of both targets within 20 s counted as one loss; an attempt with a trace not counted toward "ignored from the start" | guards (X1) | provisional (reason to confirm) |
| Circuit-alarm hysteresis 1 K; its time 1–120 min | control (X4) | provisional (reason to confirm) |
| Design flow at least the room + 5 K; design outdoor at most the room − 10 K | form (X5) | provisional (reason to confirm) |
| The suggestion's evidence: 28 days, and up to 180 where the plugin sets the water and a band is short of burns, only the days begun since the lowest water was last changed counting, in every band; 20 burns a band; a share of 0.5; 2 K bands from 10 to 90 °C; 50 % opening; one 2 K step; 2 K under the caps; the wall-thermostat issue after 30 min; the 25 °C migration floor | monitor (X6, W53) | provisional (reason to confirm) |
| The early building values: from 3 heating days, a threshold weighed around 15 °C with 2.5 K (2 K around one that counts), a scatter starting as 4 days of 15 %, a correlation of 0.5 until 10 days can tell it, a range never under ±15 %, none at ±100 % or wider; a reset undone for up to a year | `core/building.py` (W34) | the owner, 2026-12-25: the values should show much sooner, with their accuracy. Loga (2004) for 15 ± 2.5 K (heating limits of 10 to 18.3 °C), Smertinas et al. (2025) for weighing what is known beforehand; checked on `sim/house_days.py`. Provisional |
| Relay timer tolerance 60 s; a flow rise of 5 K as proof of heat; 20 remembered contexts | control (X8) | provisional (reason to confirm) |
| Alarm holds 5 min; an unknown input held 1 h; 50 % known flame; the limit − 2; 2 K; a 10-K slope span; 0.05 bar/K; 40 °C; 0.1 bar; a pressure sample every 10 min, taken after 10 min without a flame | `core/alarms.py` (Y1) | provisional (reason to confirm) |
| Hot-water inference 0.35–0.65; 12 h; 6 h; 10 min; 1 h | monitor (Y2) | provisional (reason to confirm) |
| Building model: 8 K; 12 K; 2 K; 3 of 4; 2 of 3; outdoor readings within −30…+30 °C | monitor (Y3) | provisional (reason to confirm) |
| A measured loss used only from 21 heating days | `core/building.py` | decided at K4 (the user, 2026-11-17): published methods need about 3 weeks of heating-season data (IEA EBC Annex 71; SMETER) |
| A measured loss shown with its 95 % range from the fit, widened for days that follow each other (lag-1 autocorrelation of the residuals, effective sample size), never under ±15 %, held at ±100 %; above ±50 % shown, never used; the heating threshold from the days' change point once a week of days lies on each side of the threshold in use | `core/building.py`, `core/regression.py` | I13.4 (the user, 2026-11-26): ±15 % the best published methods reach (Annex 71); correlated daily residuals give ranges too narrow (IEA EBC Annex 58); change-point models (Meng, Mourshed, Wei 2018). ±50 % and a week on each side: provisional. On `sim/house_days.py` the range held the true loss in 186 of 194 winter months |
| A week's gas per degree-day shown from 14 K·day, with a 95 % band from the signature line's scatter (the week's spread with the days' lag-1 correlation) | `core/weekly.py` | I13.5 (the user, 2026-11-26): 14 K·day is 7 days 2 K under the threshold, the threshold's own tolerance (2 K); Phillips and Wilson 2024 for the scatter. Provisional |
| The hot-water self-check: 28 days, an 8 K outdoor spread, a slope of 3 widened standard errors and 3 % of the mean per K | `core/dhw_check.py` | I13.5: hot water about flat through the year (Phillips and Wilson 2024); colder mains water explains 1–1.5 % per K, 3 % is twice that. Provisional |
| The hot-water request off after 5 min without a charge, on Home Assistant's monotonic clock; refused while "hot water active" is on within its 2-hour rule | `core/hot_water_request.py` | the owner (2026-12-08): 5 minutes for the charge to start, the request cleared by the plugin so it never stays on. Provisional |
| What the removed built-in "heat now" still owes: written back once where the entity still shows the raise, matched within 0.5 K, confirmed within 2 min; no write where the old run's 3 tries were spent; its repair issue after 5 min with the entity away | `core/heat_now_return.py`, `heat_now_return.py` | I22.4 (the owner, 2026-12-08): the old run's own values (I14.21: 0.5 K and 2 min the tile's, 3 tries the owner's limit of 2026-11-30), so a raised setpoint is never left behind and nothing is written twice. Provisional |
| The rooms that can never call the boiler alone named in a repair issue once one waited 3 h at full demand over the last 7 days, VT's activation delay left out, both of VT's thresholds known | `core/zone_call.py` | I22.17 (the owner, 2026-12-08): the notice leads the user to lower a threshold in VT, which brings more starts, so it waits for a pattern — more than one cold morning's wait —, not one event. Provisional |
| An unmixed floor's highest water above 55 °C confirmed once, the confirmation kept with the circuit for that value — since I28 a floor's behind a mixing valve the plugin runs too | `config_flow.py` | I22.18 (the owner, 2026-12-08): EN 1264's 29 °C floor surface in living areas, which a typical floor passes above a supply of about 54 °C (Uponor; [literature](literature.md)); the floor is the user's to judge, and the plugin's limit cuts nothing |
| A mixed circuit's claim: the boiler's water at least its target + the excess (first 5 K behind a motor-driven mixer, 10 K behind a fixed valve; a field of 0 to 20 K, on the target, not on the maximum); the boiler's water the highest water of the groups that call | `core/mixing.py` (`EXCESS_FIRST_K`), `core/water.py` | the owner's answer 3 (2026-12-09), the makers' most common factory value: Siemens RVS46 line 830 and Brötje ISR-Plus 5 K, Buderus Logamatic 4321 "Anhebung Kessel" and RC310 "Mischeranhebung" 5 K, Kromschröder E8 "KURVENABST" 5 K; Viessmann 8 K, Wolf MM 10 K, Weishaupt 2 K, Vaillant 0 K. The highest request: Siemens LMS14 §6.12.5, Kromschröder E8 p. 17, Wolf MM p. 28, Viessmann p. 46 ([literature](literature.md)) |
| A group's claim held 15 min after its last call, or one of its slowest room's VT cycles where longer; its fall once the claim has expired, through the ramp or the fall's own rate; the rise through the ramp, except a group that begins to call, which sets the water at once to 2 K below its own (W55; beside a mixing valve the plugin runs only where that valve can follow, W58); a new start at the calling group's own water with no ramp | `core/water.py` (`HOLD_S`, `HOLD_CYCLES`) | the owner's decision of 2026-12-09 ("no swinging water"), changed on 2026-12-24 from 30 min or two cycles after the simulator's trial (`plan-w32-water-by-callers.md`, Q3); the plugin's own, provisional: no maker holds a circuit's request this long — their circuits ask without a break, while a TPI room calls only in the "on" part of each cycle; an off-delay longer than the signal's period (Siemens 2021, Adnan 2013) and a plant's off-delay and slow trim (ASHRAE Guideline 36, Addendum y, §5.21.2 and §5.21.4.1); 30 min spans two 10–15-min cycles (BRE 2017, Honeywell DT90) |
| The excess checked: a repair where the cap of the boiler's water is under a mixed circuit's highest water + its excess | `control_config.py` (`mixing_margin_short`) | Wolf MM p. 29: the boiler's maximum at least the mixed circuit's maximum, its margin and the burner's switching difference (HG08 ≥ MI02 + MI03 + HG01) |
| The mixed water too hot: above the circuit's maximum by 2 K for 60 s closes the valve, until the water is back at or below the maximum | `core/mixing.py` (`OVERHEAT_K`, `OVERHEAT_S`) | the plan's, kept after the literature (provisional): between ESBE's cut at the maximum itself (90C) and Danfoss's alarm after 10 min (ECL, A230); a class B sensor reads within about ±0.5 K at 40 °C (IEC 60751), so 2 K is no sensor error; opening again at the maximum, as ESBE |
| The valve does not close: still above the maximum + 2 K 180 s after the close — a valve run time of 120 s and the 60 s — caps the boiler's water at that circuit's maximum | `core/mixing.py` (`VALVE_RUN_S`, `STUCK_S`) | Wolf MM: the boiler locked out when the floor's limiter opens, as a mixer that no longer closes is the failure a limiter is for; 120 s the makers' default run time (Siemens RVS46 line 834, Buderus RC310, ESBE 90C); provisional |
| The mixed water's sensor lost — unknown, unavailable, not a number, outside −20 to 110 °C, or past the boiler's flow's age limit — closes the valve at once; a drive that cannot close holds the boiler's water at the maximum | `core/mixing.py`, `mixing_drive.py` | Danfoss ECL (A230) pp. 25, 28, Viessmann codes 40, 44, 48, 4C ("Mischer wird zugefahren"), tekmar 354 close the valve; Buderus MM100 sets a fixed position, relying on its required limiter — the plugin cannot rely on one being there, so it closes |
| A, the target while closed: the entity's own lowest, 10 °C where it tells none | `core/mixing.py` (`CLOSED_TARGET_C`) | a water temperature no floor or radiator heats with; provisional |
| A, writes: a change of at least 0.5 K, or the entity's step where larger; at most once a minute; a held target sent again every 5 min; a safety write at once | `core/mixing.py` (`TARGET_STEP_K`, `TARGET_INTERVAL_S`, `TARGET_REFRESH_S`) | controllers do not act on less (Danfoss ECL's neutral zone 3 K, Wolf MM's 1 K); ESPHome writes its flash at most once a minute; the plugin's held writes every 5 min (`core/guards.py`); provisional |
| B, the loop: every 30 s; 2.5 % per K; an integral time of 240 s; a neutral zone of ±0.5 K | `core/mixing.py` (`VALVE_INTERVAL_S`, `VALVE_KP`, `VALVE_TI_S`, `VALVE_DEADBAND_K`) | Siemens RVL470 Xp 32 K (about 3 % per K) and Tn 120 s, Danfoss ECL Tn 50 s, a rough SIMC estimate of 2.5–5 % per K (Skogestad 2003); 240 s, twice Siemens's, the cautious side — a mixing loop is quick (the pipe and the actuator), the floor's slowness belongs to its curve; Wolf MM acts on nothing under 1 K; provisional |
| B, its steps: opening by 5 % at most, closing by 20 % at most, a move under 1 % not written; an incremental loop within 0–100 %, nothing integrated while clamped; a step counts a minute at most; each new call from closed | `core/mixing.py` (`VALVE_OPEN_STEP_PCT`, `VALVE_CLOSE_STEP_PCT`, `VALVE_MIN_CHANGE_PCT`, `VALVE_MAX_DT_S`) | opening is the risky way, so closing goes faster, as Kromschröder Lago's defaults; the incremental form against windup (Åström and Hägglund 2006; Caparroz et al. 2026); the bounds the plugin's own, checked in the simulator (I28.6); provisional |
| B, a close for safety: 0 % sent whatever was written last, again every 60 s while it lasts; a last reported position above 5 % counts as open, and after 180 s with the sensor lost holds the boiler's water at the circuit's maximum | `core/mixing.py` (`CLOSE_REPEAT_S`, `VALVE_OPEN_READ_PCT`, `STUCK_S`) | the plugin's own (W60, the owner, 2026-12-26): the valve may have been opened since the last write; many valves report a percent or three when closed (assumed); provisional |
| B, as the setpoint goes up at once: from a rise of 3 K a position for the new water, held for 120 s of the command to heat; the return 5 K below the target, no water counted under the target + 1 K, the boiler's reading counted 3 K above the old setpoint at most; the step only with that reading more than 1 K below the new setpoint and at most 1 K below the mixed water; then an integral time of 48 s for 10 min while the mixed water is over 1 K short | `core/mixing.py` (`X_MIN_RISE_K`, `X_HOLD_S`, `X_RETURN_BELOW_K`, `X_WATER_ABOVE_K`, `X_FLOW_RISE_K`, `X_FLOW_MARGIN_K`, `REOPEN_S`, `REOPEN_TI_S`, `REOPEN_SHORT_K`, `IDLE_CLOSED_S`) | the plugin's own, from its simulation of random houses (`plan-w55-water-rise.md`, W58), not from a measured house; provisional |
| B, valve held back while hot water heats (W58): it only closes, for 20 min of hot water and 2 min of tail (`HOT_WATER_BELIEVED_S`, `HOT_WATER_TAIL_S`), and stands no wider than `100 × (6 / (flow − target + 5))^0.6` per cent for the boiler's measured water (the return 5 K below the target, 1 K above it counted, a power of 0.6: `WATER_SHARE_POWER`), where the water is over 5 K above the setpoint (`HOT_WATER_RISE_K`); then, while the signal lasts, up to 1.5 times that limit (`HOT_WATER_WIDER`); free after 2 h of hot water with no pause over 2 min (`HOT_WATER_MOST_S`); the quicker reopening (48 s) from the 22nd minute and for 10 min after any hot water | `core/mixing.py`, `control.py` (`_dhw_run_since`) | the plugin's own, **from its simulation of random houses alone, no real house measured**: the limit, **the factor 1.5** (tried against 1 only, no source names a factor), **the quicker reopening from the 22nd minute** (the owner decided the 10 minutes after hot water; the rest rests on the simulation) and the 5 K. In the simulation the safety closed the valve after hot water in 23 to 34 % of houses; with the rules, in none in most cases, and in 13.8 % at the worst (the highest water equal to the target, a tank for 90 min). Read from makers: the valve only closes in hot water (Viessmann, Sorel, TECH, Buderus); the mixing law (Shinskey; GRDF Cegibat 2015 describes a valve that opens only partly for hot water); hot water believed for a limited time (Honeywell 20 min, Danfoss 35, Siemens, Vaillant and Burnham 60) — but at their limit the boiler itself goes over to heating, ours does not, so the cap is what makes 20 min safe; the power 0.6 is one maker's valve (ESBE VRG130, read off its chart). No maker sets a valve by the boiler's measured water ([literature](literature.md)); provisional |
| B, closing in proportion (W58): from 3 K above the target (`CLOSE_IN_PROPORTION_K`; less where the highest water is near it), a close of `position × (5 / (5 + over))^0.6`, at most 10 points a step (`CLOSE_IN_PROPORTION_STEP_PCT`), with or without hot water | `core/mixing.py` | the plugin's own, from its simulation: the boiler lit 15 to 60 min late closed for safety in 4.0 % of houses instead of 18.0; the step of 10 % rather than 20 % (the open project Ctrl closes about 5 % per 30 s; the whole correction repeated before the sensor shows the last is warned of by the regulation literature); closing faster than opening is sold (Kromschröder Lago, Danfoss); **a step that grows with the position is ours alone**, no source names it. Provisional |
| A floor behind a mixing valve the plugin runs: 45 °C offered as its highest water; the field names 55 °C for cement and calcium-sulphate screeds | `config_flow.py` (`MIXING_FLOOR_MAX_C`, `SCREED_MAX_C`) | DIN 18560-2 with EN 1264-4: the heating elements' zone at most 45 °C in mastic asphalt, 55 °C in cement and calcium-sulphate screeds (Baunetz Wissen, a secondary source); the makers' floor defaults 45 °C (ESBE 90C), 48 °C (Buderus RC310), 50 °C (Wolf MM) |
| A floor behind a mixing valve the plugin runs: control blocked until its own safety limiter is confirmed | `control_config.py` (`mixing_floor_limiter_not_confirmed`) | EN 1264-4:2021 §4.2.2.5.1 (read in its final draft): a safety device independent of the control, working without power, cuts the floor's heat; Buderus MM100, Viessmann, Wolf MM and ESBE 90C require one |
| A mixed circuit's target journaled from its first value, then on each change of 1 K or more | `core/journal.py` (`MIXING_STEP_K`) | as the water setpoint's entries (1 K); provisional |
| A restart of the boiler's interface: changes of the restart indicator within 10 min are one restart; a flame out from 5 min before to 1 min after it is the restart's; 200 moments kept | `core/interface_restart.py` | I22.19 (the owner, 2026-12-08): the plugin's choice, so a counter that goes back or a sensor that keeps changing is one restart, and the device's own stop and the boiler's late report both count. Provisional |
| The count of the interface's restarts, for the user: a change of the indicator counts once 10 min or more after the last one counted; 8 days and 200 moments kept, 24 h and 7 days shown | `core/interface_restart.py` | W29: the plugin's choice, beside the journal's 10 min that slide with each change, so a gateway that restarts every 6 minutes is not one restart. Information only. Provisional |
| The warning about VT's outdoor sensor: half VT's safety delay with the sensor gone, while a room asks for at least VT's safety minimum; past the delay after VT has cut a room (at once, with the sensor gone for half the delay), past 1.5 times it where the sensor still reads | `core/vt_safety.py` | W21: no publication gives a share. Half of VT's default 60 min is 30 min, as ASHRAE Guideline 36 waits before an alarm (§5.21.11); 1.5 times keeps a weather service that refreshes every 55 to 64 minutes quiet. Provisional |
| The hysteresis drift over weeks: the last 7 days' daily medians against days 21–42 before; 5 pauses a day, 4 and 10 days; 3 K or twice the base's robust scatter | `core/alarms.py` | I13.5: the windows' middles 28 days apart, so 1 K a week shows as 4 K; no domestic-boiler source gives limits (general control-chart practice). Provisional |
| The pressure trend: moments with the pump — its own signal, else the boiler's heating mode — still for the 10 min before, as the flame, compared apart from those with it running; the still ones first, the running ones where those are too few (a pump that runs all season); the recent window grows from 24 h to 48 h, then 72 h, until it has 15 samples, never into the baseline, which keeps 20 | `core/alarms.py` (`MIN_RECENT_PRESSURE`, `PRESSURE_RECENT_HOURS`) | I31.10 (a real boiler's history, 2026-12-13): the pump's push read some 0.45 bar higher, and mixed with still moments it made the slope negative; over 291 hours the trend was judged in 288 instead of 158, with no warning; with 10 samples it warned falsely for 45 hours. Provisional |
| The hysteresis drift does not apply where the burns end with the call: at least 10 burns ended with it, and the burner stopping by itself while asked — the call still on 60 s after the flame went out — in no more than 20 % of the burns that had a call | `core/alarms.py` (`burns_follow_call`) | I31.10 (a real boiler under control, 2026-12-13): 1 burn in 20 stopped by itself, never 10 pauses a day — the drift would stay unknown for good. Provisional |
| Burns under 3 minutes shown beside the fuel lost to starts | `core/metrics.py` | I13.5: the efficiency cost of cycling sits under 3 minutes (Bennett et al. 2019, from Orr et al. 2009) — 1.5 % lost at 3 minutes in the EST/GASTEC field trial (2009, Table 3) |
| "The rest" of the day-to-day change within 15 % of the day before shown as normal variation | `core/report.py` | K4 (the user, 2026-11-17): daily figures are mostly noise and thermal lag; the 15 % provisional — no published number, 0.4's regression gives the house's own scatter |
| Forecast call timeout 30 s | forecasts (Y4) | provisional (reason to confirm) |
| Starts and ignition alarms unknown when the last analysis is older than 15 min; the last-run record written every 10 min | monitor (Y2) | provisional (reason to confirm) |
| The wish's restore waited for 60 s (given back by the setup since I11) | control (V3) | provisional (reason to confirm) |
| A write's timeout 10 s; a control step counts 60 s at most | control | provisional (reason to confirm) |
| The "add water" threshold accepted within 0.1–2.0 bar | options (Y1) | provisional (reason to confirm) |
| The oldest VT 10.6.5, compared as 10.6.4 — what its manifest says (the newest, 13.0.2, is tested) | `vtherm_link.py` | decided 2026-11-25 (I12.6); raised when a VT change is needed |
| A started thermostat that VT has not handed over within 15 min: the "reload VT" repair issue | `feature_manager.py` | provisional (reason to confirm) |
| A day counts when 90 % of it is known; its degree-days need 80 % | monitor (Y2) | provisional (reason to confirm) |
| The lowest-water-temperature suggestion never above 50 °C | monitor (X6) | provisional (reason to confirm) |
| Control waiting for the gateway's read-back: a repair issue after 5 min, at error level where a hand-back stops heating | control (Z4-10) | provisional |
| A command ignored from the start where a hand-back stops heating: an error-level repair issue | control (Z4-11) | decision 6 kept (no hand-back, no block) |
| An undeclared relay timer: switch-offs within 60 s of the same on-period age, or a whole multiple up to 3×, of a timer of 9 min or more (10 min less the 60-s tolerance); once recognised, renewed every min(length ÷ 2, repeat interval), its length and switch-offs stored | control (Z4R-02, Z4R2-01, Z4R2-05) | the 10-min floor decided by the user 2026-10-03, its 60-s tolerance KD-02; the rest provisional |
| The shortest relay timer: 10 min declared, recognised from 9 min (a measurement a minute short allowed, KD-02) — a shorter declared one refused by the form and read as "I don't know" when stored; shorter regular switch-offs counted, the fourth within 24 h a step aside with an issue naming their length | relay, options, control (K4.2) | decided by the user 2026-10-03 |
| A setpoint not shown: "confirmation missing" and a repair issue after 5 min of a known read-back showing another value; an error where a hand-back stops heating | guards, control (Z4R2-03) | provisional |
| A two-valued target's previous state — heating on/off, the external-control switch not seen on — exempt at most 300 s after the send, the value from before the plugin included; a new value read back only by its own echo (a report at least as new as the send, not possibly an earlier send's) | guards, control (Z4R2-03, Z4R3-01) | decided by the user 2026-10-03 |
| Heating on/off stuck: judged once its read-back has not changed while the other state was sent at least twice, each unshown for 3 × the longest of the last 10 echo delays (trusted from 3 echoes) + 30 s, the first 5 min ago or more | guards (KD-01, KDF-01) | provisional |

The steps of `docs/en/development/plans/plan-0.2.2.md` that build these values record their reasons; a value a step
finds it needs beyond this table is added with "reason to confirm at K4", as a diff for consent.

### Forecast roadmap

| Step | Use of the forecast | Stage | Release |
|---|---|---|---|
| FC0 | record forecast snapshots from day one | Monitor | 0.1 |
| FC1 | ~~summer/winter switch from a multi-day forecast~~ — struck by the user on 2026-10-10: summer and winter stay VT's | — | — |
| FC2 | anti-cycling planning for mild hours ahead — parked (the owner, 2026-12-15); it would have to be decided against principle 12 and decision 13 | Anti-cycling | none |
| FC3 | anticipation for slow emitters (underfloor) | Forecast | later, after the water temperature and the circuits (`docs/en/development/plans/plan-0.3.md`) |
| FC4 | wind and sun correction of the curve | later | later |

FC0 comes first because the recorder does not keep forecasts: HA provides them only through the
`weather.get_forecasts` service, not as entity attributes (verified 2026-09-24). The plugin
stores snapshots itself to measure forecast error per horizon and learn the lead time — FC3 has
nothing to learn from without them. Forecasts are read from HA weather entities; the plugin
itself never goes online.

Source: any HA weather entity the user picks. An hourly forecast enables FC3 (and FC2, if it is ever
taken up); a daily-only source switches them off with a visible reason.

## 8. Prior art — what we take

### SAT (Smart Autotune Thermostat)

Ideas only — re-implemented from scratch. No SAT code is copied, so SAT's GPL-3.0 does not apply
to this plugin.

| Idea | SAT module | Where here |
|---|---|---|
| Duty cycle from overshoot: `(requested − reference) / (actual flow − reference)` | `pwm.py` | Anti-cycling |
| Starts-per-hour budget instead of a fixed pause | `pwm.py` | Anti-cycling (to be decided against principle 12, decision 13) |
| Gating of learning samples (stable modulation, flow near setpoint, no duty cycling) | `minimum_setpoint.py` | Water-side learning |
| Return temperature as a correction of the minimum setpoint | `minimum_setpoint.py` | Curve tuning (condensing) |
| Bounded parameter nudges with an average of recent optima | `heating_curve.py` | Curve tuning |
| Fresh flow read right after writing a setpoint | `mqtt/opentherm.py` | Later (§9, S-60) |
| Overshoot calibration procedure | `overshoot_protection.py` | Later (§9, S-60) |
| Gas estimate from modulation | — | Monitor |

**Not taken:** its room controller, its constants (e.g. a minimum burn of about three minutes),
manufacturer files (S-59). The plugin has no minimum burn of any length: to keep a burn going it would
have to force the heating, VT's call and the rooms' valves, against the boiler's own automation (the
owner, 2027-01-01; §11).

**Where we do better:** control handed back on unload, connectivity checked before writes,
explicit keep-alive — SAT sends the setpoint only when its loop runs.

### Google Nest

| Nest feature | Here | Stage |
|---|---|---|
| Long burns at low water (OpenTherm + True Radiant) | main strategy: low, long, rare | Curve, Anti-cycling |
| Seasonal Savings | seasonal tune-up of the **curve** (not room setpoints) | Curve tuning |
| Home Report / Energy History | report explaining changes (weather / DHW / settings) | Monitor |
| Furnace Heads-Up | early warning: flue gas, ignitions, pressure, hysteresis | Monitor |
| Leaf | condensing indicator | Later (§9, S-60) |
| Current weather and a forecast of the next hours | effective outdoor temperature, then the forecast roadmap | Curve, Forecast |
| True Radiant early switch-off for slow systems | earlier water reduction for underfloor | Forecast |
| DHW control over OpenTherm | a "heat hot water now" request for the user's automations; no schedule | DHW |

**Not taken:** Auto-Schedule, Home/Away, Early-On, Sunblock, time-to-temperature (room and
occupancy layer — VT's job); Rush Hour Rewards (not relevant to gas).

## 9. Later / excluded

**Later (out of current scope):** load-based setpoint (strategy C); wind and sun correction of the
curve (FC4); gas-usage modes (eco / balanced / comfort); emulated OpenTherm thermostat; built-in
support for more devices without writable entities (EMS-ESP, ebusd, BSB-LAN, as needed); the gas
estimated from the boiler's power where no gas rates are given.

With no release yet, unless the user names one at K4 (S-60): the fresh flow read after a write; the
overshoot calibration; the boiler's MemberID and supported messages; the condensing indicator; the
boiler's installer settings; relay commands beyond a switch and a boiler thermostat entity (VT's
free-form actions), if asked; a separate echo entity for a relay; for the power user (§4) the raw
cycle data, the building fit's rejected samples and manual edits of learned values; boiler data read
from the integration as suggested parameter values (§6). The circuit control "controlled separately"
(`docs/en/development/plans/plan-0.2.3.md`, Open after 0.2.3, item 52) is built in 0.2 as a circuit
"controlled by other automation" (§5; I8.8). With a release: the "apply" mode of the lowest water
temperature (later, once the simulator shows it helps); the wall thermostat as a fallback for Home
Assistant failing — one way, VT to the thermostat: the user picks the thermostat's setpoint entity
and a VT zone, off by default; rounded to the thermostat's step, never stored in the thermostat's or
the gateway's permanent memory, nothing sent in the recognition period (later;
`docs/en/development/plans/plan-i8-boiler-forms.md` I1); radiators and underfloor behind a mixing
valve as one written circuit plus passive fixed circuits (later; a circuit behind a mixing valve the
plugin runs, with a target of its own, is built in I28, §5 — it replaces plan 0.3's W14). The
recorded "heating commanded" entity and event, planned for a later release, are built in 0.2 (the
user's decision of 2026-10-14): **Heat call** (on, off with why not, unknown while not controlling —
`core/boiler_call.py`), the rooms calling (**Calling for heat**), and the event
`vtherm_smart_boiler_boiler_call` when the call changes or VT's central boiler begins to wait its
activation delay. Since I12 VT's central boiler stays and decides when to heat; the plugin may refuse,
by the exceptions of principle 12, and from VT 14 it tells VT so (§7). VT's Auto-TPI skips its
learning while that boiler is off, as VT intends.

**Struck by the user on 2026-10-12:** SmartPI's "better signal" — reading its controller's
own output (`u_pi`, `u_ff`) instead of the zones' duty cycle (S-29); nothing of SmartPI is read
since I12.9, so nothing of S-29's SmartPI part remains.

**Struck by the user on 2026-10-10** (`docs/en/development/plans/plan-i8-boiler-forms.md` B):
summer/winter switching of any kind (FC1; lifted on 2026-12-18 for the outdoor cut-off alone, a
switch on the current outdoor temperature — FC1, a switch from a forecast, stays struck), the
warning for zones the boiler does not feed, the proposal to the SmartPI and adaptive TPI authors, a
wiring field for the relay.

**Excluded:** heat pumps, room regulation, valve control (the rooms' valves; a circuit's mixing
valve is run since I28, §5), sending data outside.

**One narrow exception: the plugin writes a room's valve** (W9, the owner, 2026-12-15 and
2027-01-01). The option "Keep the last valves open until the pump stops" holds the last open valves
through the boiler pump's overrun after a heating burn, so that the pump does not run on against
closed valves. It is off by default (§7). What the plugin writes is this and nothing else: **the
closing VT asked for and the plugin put off.** VT asks to close a valve, the plugin answers that it
will see to it, leaves the valve as it stands, and later writes the very value VT asked for. It
writes no valve it is not holding, never opens one and never moves one wider. It holds only the last
open valve; with the limit of open valves on (principle 12, exception 8), as many as its stop sum
needs.

**The risk.** VT does not close a held valve by itself, so the closing is the plugin's to do:

- If Home Assistant crashes, or the plugin is switched off or removed, while a valve is held, the
  valve may stay open until the plugin's next start, or until VT next moves it or somebody closes it
  by hand. The room gets warmer than asked. The same where the thermostat is changed meanwhile or the
  valve is gone from Home Assistant. Except after a crash, a repair names the valve.
- A valve that misses the command stays open. The plugin reads it back, writes again, and after 10
  minutes an alarm names it.
- A command that reaches the valve late may shut it after VT opened it again. The room then stays
  cold until VT next moves the valve; a repair says so.

On any failure — a lost signal, a stop, a hand-back, the boiler's fault — the hold ends and the valve
is closed as VT asked. Everything else about the rooms' valves stays excluded: the plugin never opens
or closes them for heating, never decides a room's heat, and never holds a valve against VT outside
that time. The option does not replace a bypass.

## 10. Assess alongside control

The Monitor stage lets any user assess their installation, before control or alongside it:
cycling at low load, burn times, condensing share and the building load versus the boiler's
minimum power. Regular users get a boiler diagnosis with each reason in plain words; power users
get the underlying metrics. Control may be switched on from the first day (the user's decision, 2026-10-08): until
the user switches it on, the boiler runs as before — under VT's central boiler, a wall thermostat
or its own regulation — and the plugin only watches; once on, nothing moves on its own beyond
firm bounds — the water follows the user's own curve within the lowest and highest water
temperature, and nothing learns under control in this version (principles 8 and 13; the tuning
band comes later) — so a week's wait protects nothing. The diagnosis needs 7 days of data, a value in the code since I14.14, counted in
calendar days from the entry's creation, so a lost store does not restart them (answer K). Until
then it says "not enough data" (S-43).

The boiler diagnosis (I15.3, the owner's decision of 2026-11-30, replacing the control verdict:
"our plugin exists to control the boiler") is the boiler's own condition, a diagnostic screen:
"fine" (no problem found, enough checks made), "worth a look" (a problem found) or "not enough
data". It says nothing on enabling control, and control never reads it. It covers every day with
data, with or without control — it shows the boiler as it runs now — and counts the days under
control. Only heating burns count (`core/metrics.CH_KINDS`); without a hot-water or heating
signal the split of the burns is a guess, and it says so. The Smart Boiler page says each reason in
plain words with its figures — the outdoor temperature above which the house needs less than the
boiler's lowest output, the mean burn, the condensing return — and no source codes; the sources
are here and in the user guide.
- The problems: frequent starts, much fuel lost to starts, little condensing, and a load often
  below the boiler's minimum where the boiler cycles fast or its minimum is half the design load
  or more. A value between "fine" and a problem is information, with both limits.
- Short burns are judged by the fuel their starts cost (the EST/GASTEC trial's model); a load
  often below the boiler's minimum is information, a problem only where the minimum is half the
  design load or more or the boiler cycles fast; "good condensing" follows the fuel; a diagnosis
  on fewer than 21 days with heating is provisional (the values and their sources: §7, fixed
  values; the owner's decision of 2026-11-30). The load check counts only with a heat
  loss and a heating threshold that are both measured with confidence (at least 0.5): a
  rule-of-thumb default decides nothing (S-17), and nothing of the house is entered (I14.11).
  Until then the diagnosis names what is missing and how far the measuring has got.
- "Fine" only with at least 3 of 4 checks made — 2 of 3 for a non-condensing boiler
  (provisional); otherwise "not enough data", with the count (S-32). A problem found makes
  the boiler "worth a look" however few checks were made.
- Gas measured while the burner is off — other consumers on the meter — is reported apart, not
  counted as heating gas (S-31; provisional).
- The building model feeds the monitor only; it is visible and resettable. Bounded learning
  (principle 13) covers what control uses.

The diagnosis covers the latest 28 days with data, a value in the code since I14.14; its load
share covers every kept day, the season so far. The checks that depend on the weather are
weighed by 5 K outdoor band to a reference season — the Ecodesign average season until a full
year of days is kept, then the house's own — and the diagnosis says how much of that season it
has not seen yet; below 60 % seen it is provisional. It is built from daily summaries the plugin
keeps for up to a year, filled at start from the recorder as far back as the recorder reaches,
so it does not depend on the recorder's settings. Degree-days are
the hourly integral of how far the outdoor temperature is below the building's heating
threshold; gas per degree-day leaves out the gas for hot water where hot-water heating is known.
Starts per hour count the hours with heating.

## 11. Open decisions

- The thermostat-like mode with an OTGW (later): with a physical thermostat (override) and without
  one (`AA` injection — does the boiler heat on its own regulation without `CS`); firmware
  version that added `RT` and `BS`; what ESPHome OpenTherm and EMS-ESP take (before that).
- Lifting the block on control without a heating switch ("off" as a low setpoint) and on
  decision 1's low `CS` with `CH` left alone: only the user, on the research of whether a
  low setpoint stops both the boiler and its pump — even if that research is favourable
  (decision 11, answer K; L4 of `docs/en/development/plans/plan-0.2.1.md` is closed by decision 11). Lifted already
  for EMS-ESP alone, whose own setpoint 0 keeps heating off (the user, 2026-10-08; I6,
  decision 4). K4 closed with the block in place (the owner, 2026-12-08).
- From I6 (`docs/en/development/plans/plan-i6-connection-setup.md`, "Open after I6"): the connection
  table's values (K4); merging the three highest-water-temperature fields — the boiler's, the
  circuit's, control's — which the curve names meanwhile (K4; the circuit's and control's merged in
  I8, decision F2); pellet and biomass as heat sources; controlling several circuits at once (built
  by W32 for any number of circuits fed straight and one circuit the boiler mixes, over ESPHome and
  EMS-ESP; circuits behind a fixed valve or run by other automation are controlled since I8.8,
  and circuits behind a mixing valve the plugin runs, each with its own target, since I28; what
  W32 refuses stays with the board's item CH2); the room-temperature mode itself (later); a hint that a boiler often reporting
  heating and hot water together may have no hot-water priority.
- The first published version and the repository's content (decision 16): the version after
  the independent check of 0.2.2 and at K4 — provisionally pre-release 0.2.2b1, then 0.2.2; the
  content at K5 (changed on 2026-11-29: the first release is the beta 0.2.3-beta.1, a GitHub
  pre-release, `docs/en/development/history-to-0.2.7.md`).
- A restart pause (I13.6, 2026-11-26): tried on the simulator and not built, so principle 12 has no
  such exception. A pause of 3 minutes after a heating stop cut no start in any case: VT's cycles of
  5, 10 and 15 minutes, −5 °C and +8 °C with the daily swing, the zones' cycles in step or not, with
  or without the boiler's own 3-minute timer. VT's TPI starts the boiler once per cycle, and a pause
  shorter than the cycle only shortens the next pulse; a boiler with its own 3-minute timer already
  holds the burner that long. With its cut-short at a room 1 K short, a 5-minute pause cut starts
  only at VT's 5-minute cycle, as a 10-minute cycle does with warmer rooms; at a 10-minute cycle it
  cut none and left the rooms up to 0.13 K colder. Fewer starts come from a longer VT cycle (10–15
  minutes, the plugin's advice). Still open: whether a boiler's own timer acts after an OpenTherm
  "heating off", and rooms with fan convectors (not simulated).
- The provisional decisions below, marked (provisional), were to be confirmed or changed by the user
  at the review before anything reaches a real boiler (`docs/en/development/plans/plan-0.2.md`, K4).
  **K4 closed on 2026-12-08** (the owner), before control's first run on a real boiler: every
  provisional decision and value is kept as built, and each is checked again on that boiler's data;
  the blocks stay, control without a heating switch among them; a hand-back that stops heating, as
  on a stand-alone gateway, is accepted as designed.

**Decided**

- License: **AGPL-3.0-only** (the owner, 2026-12-14): free for anyone, and whoever builds it
  into their own software or offers it over a network shares their source under the same license.
  All logic and code are written from scratch; no code is copied from any project, other projects
  are sources of ideas only.
- Tuning band: Low / Medium / High = 3 / 8 / 15 % of the flow-over-room difference at the current
  outdoor temperature, never below 1 K; Custom for power users. Beyond the band: suggestions only
  (provisional).
- Clocks: a control step every 10 s, which checks freshness and switches heating on and off with
  VT's decision; the water temperature is decided every decision interval (an option,
  default 5 min, VT's default cycle — the plugin does not read the zones' cycles); keep-alive
  every 30 s where the write path needs it — OTGW requires `CS` at least once a minute, 30 s
  keeps a margin.
- OTGW equipment database: not bundled. The plugin uses the boiler's MemberID and supported
  messages when the integration exposes them; boiler profiles are our own.
- 0.2 controls in flow-setpoint mode only; room-value mode comes later (2026-09-24); renamed the
  thermostat-like mode and redefined by the user on 2026-10-10 (§5).
- 0.2 supports every write path, for any installation: a writable entity the user picks, and
  built-in OTGW through `opentherm_gw` or its firmware over MQTT (2026-09-24).
- GitHub and every publication come after 0.2.2 — 0.2.1 and 0.2.2 correct 0.2 after its reviews;
  the first pre-release is 0.2.2b1 (provisional, decision 16) and monitors first because control
  is off by default (2026-09-24, 2026-09-25, 2026-09-27; changed on 2026-11-29: the first release
  is the beta 0.2.3-beta.1, `docs/en/development/history-to-0.2.7.md`).
- Writable flow-setpoint entities (research F1, 2026-09-24): ESPHome `opentherm` (`number`, held
  by the ESP, which repeats it itself), DIYLess (ESPHome, or its own `climate`), EMS-ESP
  (`selflowtemp` expiring — repeated within a minute; `heatingtemp` persistent). OTGW firmware up
  to 2.0.0-alpha has none; its MQTT commands are the path. All three kinds occur, so a picked
  entity has a declared write type: expiring, persistent, held, or unknown. Control writes only
  to expiring or held targets; a persistent or unknown one is never written (the user's decision,
  2026-09-25).
- OTGW (research F3, F5–F7): the topology is declared in the config flow — the gateway's mode
  and a connected thermostat cannot be read reliably through Home Assistant. With a thermostat,
  every fallback (`CS=0`, expiry, Home Assistant stopping) returns control to the thermostat;
  stand-alone, every fallback ends heating; a gateway in monitor mode allows no control — the
  control mode monitoring only (I8 B7: no longer a topology; minor version 16). "Every fallback
  returns control to the thermostat" holds for an OpenTherm thermostat only; an on/off contact on
  the terminals blocks control (decision 1, S-01). `CS` of 8 °C or more lapses unless repeated
  within a minute; below 8 °C it never lapses, so the plugin never writes it as a setpoint and
  writes "off" as `CS` of at least 8 °C with CH off. The gateway mode is stored in the gateway;
  the plugin never changes it and never sends `HW=` or `BW=`, so the DHW-enable bit stays as it
  was. The firmware's `TSet` echoes what the gateway sends, not what the boiler accepts.
  `CH=` is held: the gateway keeps a `CH=0` through `CS=0` and the override's lapse until `CH=1`
  or its PIC resets, and applies it to any later `CS` and to an on/off thermostat's demand, while
  `TSet` still carries `CS` with `CH=0` (PIC firmware 6.6, found by the review of 2026-09-24).
  Hand-back is the safe hand-back: `CS` at the lowest water temperature, `CH=1`, then `CS=0`.
- Auto-TPI (research F2; VT 10.6.5 checked 2026-11-26): it skips its learning while VT's central
  boiler is off, in zones flagged "used by the central boiler"; VT's central boiler decides with
  the plugin (I12), so Auto-TPI learns. Where the plugin refuses VT's call, a VT from version 14 is
  told, its boiler goes off, and Auto-TPI skips those cycles too (W61, §7). `set_auto_tpi_mode` is not a pure pause (it wipes the
  learning by default and rewrites the entry); the plugin neither calls it nor reads Auto-TPI.
- VT feature manager (research F4): registered once VT's API exists; a thermostat already
  running picks it up at VT's next reload, which the plugin never triggers.
- The owner's decisions of 2027-01-01 (`docs/en/development/plans/plan-w61-enough-flow.md`): the limit
  of open valves, off by default; a valve that cannot be read counts as shut and, where no other valve
  is open enough, locks heating with an alarm, for as long as it lasts; an actuator's opening time, the
  longer of VT's activation delay and a field of the plugin's; a tick for a circuit with its
  own way for the water. **No minimum burn:** it would mean forcing the heating, VT's call and the
  valves open, with the boiler's own automation on top. The least pause after heating stays: off by
  default, 3 to 10 minutes from the step that stops heating, never stopping a burn. The low-flow
  alarm after 3 minutes of burning and 5 from the flame going out (10 before), with one setting for
  it, "alarm only" or "hold heating and alarm". The last valves held open until the pump stops (W9),
  off by default, built on VT 14 while that was still a pre-release; the plugin then writes a room's
  valve, only to close it as VT asked (§9).
- The user's decisions of 2026-09-25: VT decides whether to heat, nothing the plugin counts or
  times holds heating against VT (2027-01-01: but for the limit of open valves, the least pause and a
  call from held valves alone, the user's choice, principle 12's eighth to tenth exceptions), and what the plugin learns stays within firm bounds
  (principles 12 and 13); frost protection as an exception, for every zone or one picked zone
  (2026-09-26/27: one of principle 12's stated exceptions, heating only zones that can take
  heat; removed at I12.10: frost protection is VT's); summer and winter come from VT (2026-12-18:
  with one exception, the outdoor cut-off, principle 12's sixth); VT's
  central modes act through the zones' demand, and "Stopped" is not a hand-back; a lost boiler
  link raises an alarm and hands back in every topology — stand-alone, heating stops (2026-09-26/27: a relay gets an alarm and no hand-back);
  the comfort correction's bounds; nothing written to the boiler's persistent memory; a value
  never confirmed against another steady value counts as changed from outside (2026-09-26/27:
  replaced by decision 6's four classes); with some zones unknown the known ones decide, with an
  alarm (2026-09-26/27: after a grace period of 10 min, decision 3) (§7). For the monitor: the
  diagnosis's window, degree-days and starts per hour (§10); "hot water available" is unknown while
  the flow is (§5).
- The user's decisions of 2026-09-26/27 (`docs/en/development/plans/plan-0.2.2.md`):
  1. Both gateway topologies ask what is wired to the thermostat terminals; control is blocked
     for an on/off contact and for "I don't know".
  2. One setting, the lowest water temperature, default 20 °C; 0.2.2 only suggests a value
     (changed on 2026-11-30: the default follows the boiler's technology — condensing 20 °C,
     low-temperature 40 °C, standard none, the manual's value is asked —, §7).
  3. A recognition period and a 10-min grace; with every zone unknown, a hand-back to a working
     thermostat, else no heating, with an alarm (changed at I12, 2026-11-25: also where VT's
     decision is unknown, its helper neither on nor off; at I8.8, 2026-10-12, decision F3: a
     circuit run by other automation that asks still heats where no working thermostat is
     there, §7).
  4. Frost protection heats only zones that can take heat; a repair issue for a closed one
     (removed at I12.10: frost protection is VT's).
  5. VT's activation delay carried over, 0–600 s, default 0 (removed at I12.8: the delay is
     VT's own).
  6. Four classes of outside change: lost command, ignored from the start, clipped, another
     controller.
  7. Only an internal error, the lost link, another controller, the monitor failing and "heating
     off" ignored from the start hand back; everything else informs (changed on 2026-10-05:
     "heating on" ignored from the start, and a relay that stops taking "off", hand back too,
     decisions 4 and 6 of 0.2.3, §7).
  8. Merged into decision 6.
  9. The outdoor temperature's last value holds 3 h; then the last day's mean of the recorded
     ones, held; with under 6 h of it, the curve's water at −15 °C (changed on 2026-11-30: the
     last value holds 1 h, §7).
  10. The circuit maximum limits the setpoint; an information alarm above an alarm temperature.
  11. Control without a heating switch is blocked until the user lifts it at K4 (changed on
      2026-10-08: lifted for EMS-ESP alone, whose own setpoint 0 keeps heating off; K4 closed on
      2026-12-08 with the block kept for the rest, §7).
  12. A deviating outdoor sensor: the colder of the sensor and the weather entity.
  13. Class 3 comes into 0.2.2 without minimum times or a switching cap; anti-cycling, later, is to
      be decided against principle 12.
  14. CI fetches the newest VT and SmartPI, 13.0.2 and 1.2.1 (the owner's rule of 2026-12-07:
      always the newest; SmartPI 1.2.0 until 2026-12-30, VT 13.0.1 until 2026-12-25, 13.0.0 until 2026-12-24, VT 12.1.1 and SmartPI 1.1.3 until 2026-12-22, VT 12.0.0 and SmartPI 1.0.2 until 2026-12-15, VT 10.6.5 until 2026-12-07,
      10.5.1 until 2026-11-25, 10.4.0 until 2026-10-13; SmartPI 0.4.0 until 2026-12-07), by their
      release commits on GitHub's servers.
  15. J4 provokes an unclean restart and a lost link in the test container only.
  16. The first published version after the independent check and at K4; the content at K5
      (changed on 2026-11-29: the first release is the beta 0.2.3-beta.1, a GitHub pre-release,
      `docs/en/development/history-to-0.2.7.md`).
  Also: the missing-data rule, boiler protection by the boiler's own fault, the safe hand-back,
  on/off control through a relay, and the wall thermostat on a gateway (§5, §7).
- The user's answers of 2026-09-27: C, D — a relay switched while available is another
  controller, one found in its power-cut state is a restart; E — a single untraced fall-back is a
  lost command, a second within an hour that no send explains is another controller; F — without
  VT's answer the boiler goes to a working thermostat, else no heating; G — the relay's "separate
  contact" tick; H — stepping aside is the full safe hand-back; I — the plugin's own monitor
  failing for 5 min hands back and resumes by itself; J — a "Reset comfort correction" button; K —
  a lost store means "was controlling", control returns as the user left it, the verdict counted
  only what 0.2.2 changes (it went in I15.3), lifting blocks waits for K4 (settled on 2026-12-08:
  K4 kept the blocks, §7), a gateway entry without the terminals
  answer stays stopped; L — a relay set once to its rest state at a step aside; M — the "own room
  controller" tick counts on the relay path only with the rest state "on", and is not offered on a
  gateway; N — a fourth relay restart within 24 h is another controller; O — "heating off" ignored
  from the start blocks control and hands back.
- Provisional control decisions: control for any number of circuits fed straight from the
  boiler (W32), with circuits behind a fixed valve, run by other automation or behind a mixing
  valve the plugin runs beside it (the second holding the water at its need while it asks; the
  third, since I28, at its target plus its excess while it claims the water, the claim held 15
  minutes or one cycle after its last call — the plugin's own, provisional), one circuit the
  boiler mixes (W32), and a boiler of the class "flow setpoint" or "on/off" (a relay); the curve's slope has a default (I14.12, the owner's
  decision of 2026-11-30, reversing "entered, never defaulted"); control refused while VT's own central boiler is configured (reversed at
  I12.8: VT's central boiler, its commands on the helper, is required); no monitoring period
  holds control (2026-10-08); the first setpoint of a session is the curve's value, not ramped
  from the current flow; alarm reactions as decision 7; frost protection during the recognition
  period for zones already known (removed at I12.10); control resuming by itself after an
  every-zone-unknown hand-back.
- Provisional write decisions: boiler data is there while flame and flow are known — a
  steady reading is not a stale one, as many sources report only on change; its age counts only
  with a limit the user set or the source earned (I6, decision 9); without the data nothing is written, and after 5 min an alarm
  is raised and control hands back (stand-alone, the gateway stops heating within a minute of the
  last keep-alive); a relay's link is the relay. A failed write is sent again at the next step;
  the setpoint goes before heating on/off, which is repeated with an expiring setpoint. Changes
  seen in the read-back follow decision 6's four classes, with no reaction to choose; another
  controller is rewritten once, and within a day never again, whatever the plugin wrote in
  between, then the plugin steps aside with the full safe hand-back (answer H) and is not retried
  against it. A lapse the plugin caused itself (silence while data was stale) is not an outside
  change. "Off" goes through the heating switch (built-in OTGW: `CH=0` with `CS` of at least
  8 °C); without one, control is blocked until the user lifts it at K4 (answer K); a boiler that
  ignores "heating off" from the start is blocked and handed back until the user switches control
  off and on (answer O). A heating switch is turned on at hand-back only where the boiler returns
  to a thermostat or its own control. A timeout hand-back needs expiring writes. A failed
  hand-back is shown and retried every minute until it is confirmed; at Home Assistant's stop the
  hand-back runs before integrations stop. Latches survive a restart; control comes back after
  a restart as the user left it, the wish saved at once (I11: from the store, given back by the
  setup); control waits for its blockers. The plugin's own monitor failing
  for 5 min hands back, and control resumes by itself once it works again (answer I).
- Answers to the review's questions (provisional): 3 — "heat flows" is the flame when known,
  else the command; 5 — a corrupt or lost store is unreadable: a full hand-back first, and the
  diagnosis's days count from the entry's creation; 6 — control comes back as the user left
  it, the wish saved at once; 8 — "pressure 0 = unknown" only for the gateway's sources; 9 — an
  alarm with an unknown input holds its state 60 min, then shows unknown; 10 — every options save
  but the level reloads the entry, which hands back (except where control keeps the boiler
  through the save, §7), and control then restores the boiler; the options say so (as built; K4
  may narrow it to saves that touch control, Z4-08); 11 — bounded learning covers what control
  uses, while the building model feeds the monitor only and is visible and resettable; 12 — an
  entered design load always wins (until I14.11: nothing of the house is entered since); 19 — the zone pick accepts only VT climates, checked on the server (the warning for zones the boiler does
  not feed was struck on 2026-10-10, §9); 20 — diagnostics work for an entry in setup error.

## 12. Release

The plugin is published as GitHub releases. The owner makes a tag on `main`; the workflow
Release then drafts the release with its notes from the changelog and one file,
`vtherm_smart_boiler.zip`. Home Assistant installs that zip (`hacs.json`: `zip_release` and
`filename`), and the version it shows is the one written in the zip. A beta or a release
candidate is a pre-release. How a release is made: `CONTRIBUTING.md`.

The plugin needs Home Assistant 2026.11.0 or later (the newest VT, 13.0.2, needs it, and
the plugin is tested on it), Versatile Thermostat 10.6.5 or later, and `vtherm_api` 0.9.0
or later, installed with VT and the plugin. The limit of open valves, the least pause and the last
valves held open need Versatile Thermostat 14 (§7). The license is AGPL-3.0-only. The
plugin has been in the Marketplace's default list since 2026-12-28.
