// What the boiler does now, read once (docs/en/development/plans/plan-w31-boiler-now.md, W31.1): the
// burner (hot water, heating, lit for what the boiler does not say, waiting, idle, or not seen),
// where the three-way valve sends the water, whether a pump moves it, and each circuit's state —
// from the boiler's signals the user picked, the plugin's own "Heat call", "Calling for heat" and
// Control state. The drawing, the status with its flame and the circuits' words all take this, so
// they cannot disagree. Pure; nothing of VT; no Home Assistant call.
//
// A call is not heating: the burner counts as heating only where the flame and the boiler's own
// modes say so, never from the call alone. Water is drawn moving where a pump signal the user
// mapped says a pump runs; with no pump signal picked, while the burner burns on that side
// (`movesOn`, plan-0.2.6.md W35-D1); and into a circuit only where a room device in it is open.
// Plan W45: the heating side's headers move only while some circuit is open or not known closed;
// where every circuit is known closed, the pump's green mark alone says it runs. A
// signal the page cannot read as on or off, or that Signal problems calls stale or unavailable
// (now only: it is always today's), or that shares its entity with another signal, is not known —
// never on and never off. Wrong, missing and mixed-up input reads as not known or not picked,
// never as a figure, and never as heat.
import type { HeatState, LiveInputs } from "./live";
import { isMixing, mixingFor, mixingNow } from "./mixing";
import { outdoorCutoff } from "./status";
import type { CircuitInfo, HassEntity } from "./types";
import { heatCallReason, roomsHeldOpen, valvesHeld, type ValvesHeld } from "./valves";

/** R1: on, off, not known, not picked. */
export type Reading = "on" | "off" | "unknown" | "none";
/** R2. */
export type Burner =
  | "heating"
  | "hot_water"
  | "lit_unknown"
  | "hot_water_unlit"
  | "waiting"
  | "idle"
  | "unknown";
/** R3: where the three-way valve sends the water. */
export type ValveSide = "heating" | "hot_water" | "unknown";
/** R3: a circuit's, or a branch's, room devices. */
export type Open = "open" | "closed" | "unknown";
/** R4. */
export type CircuitState =
  | "heat"
  | "flows"
  | "bypass"
  | "no_room"
  | "rooms_unknown"
  | "heat_unknown"
  // W9: no room on it calls, and the plugin holds a valve of one open for the boiler's pump.
  | "held_open"
  | "none";

/** W33: VT calls and the outdoor cut-off holds heating off (the Heat call's reason
 * `outdoor_cutoff`): the threshold and the outdoor value read, °C, each `null` where the states do
 * not hold it — a past moment keeps neither. */
export interface CutoffHeld {
  threshold: number | null;
  outdoor: number | null;
}

export interface BranchesNow {
  radiator: Open;
  floor: Open;
}

export interface CircuitHeat {
  id: string;
  /** R3's rules 1–5; "unknown" for every circuit while rooms are not known. W9: "open" too with a
   * valve held open for the boiler's pump (`heldOpen`). */
  open: Open;
  /** R3's branches; a circuit of one kind: its kind's = `open`, the other "closed". */
  branches: BranchesNow;
  /** W9: the branches open only for valves held for the boiler's pump: the water flows there, but
   * no room takes heat. Only now, and only where there is one. */
  heldOpen?: Record<Kind, boolean>;
  /** A mixing valve the plugin closed for safety that closes (R3 rule 1). */
  safetyClosed: boolean;
  state: CircuitState;
  /** Drawn in the heated colours: `state === "heat"`. */
  heated: boolean;
  /** Drawn with the dashes: the water moves on the heating side (`movesOn`) and `open === "open"`. */
  moving: boolean;
  /** W45, K: the circuit takes no water — its mixing valve closed for safety, or, the rooms known,
   * it is not open, `calling_circuits` is a list that does not name it and no room on it is in
   * `unknown_zones` (not asked for a past moment, which does not hold that list). Never a guess:
   * a list that cannot be read leaves it `false`. */
  knownClosed: boolean;
}

/** W45, W1: why the boiler stands while rooms call — the Heat call's reason, one of the three the
 * page tells. */
export type Stands = "below_threshold" | "activation_delay" | "boiler_fault";

export interface BoilerNow {
  /** Now (true) or a past moment (false): Signal problems is read only now. */
  live: boolean;
  call: Reading;
  flame: Reading;
  hotWater: Reading;
  chMode: Reading;
  pump: Reading;
  /** O10: the settings offer a pump signal to pick — only an explicit `false` from the plugin says
   * they do not (a relay that reads nothing else), so the no-pump note does not send there. */
  pumpOffered: boolean;
  /** R2: the boiler surely has no hot water. */
  noHotWater: boolean;
  /** W33: the heat call is off for the outdoor cut-off — VT calls, the plugin holds heating off.
   * `null` for any other reason, or where the states do not say it. */
  cutoff: CutoffHeld | null;
  /** W61: the call is off because the plugin's own limit of open valves holds heating off — too
   * few valves open, a valve that cannot be read, or a relay still opening (the Heat call's
   * reasons `valves_too_closed`, `small_rooms_wait`, `valves_not_known`, `valves_opening`), with
   * the figures the states give (`valves.ts`). W4: the same field tells the least pause after
   * heating (`least_pause`, no figures), the plugin's other hold; W9: and that only valves held
   * open for the pump would call (`only_held_valves`, no figures); W66: and that a room too small
   * to heat alone waits for others (`small_rooms_wait`, no figures). `null` for any other reason. */
  valves: ValvesHeld | null;
  burner: Burner;
  valve: ValveSide;
  /** The boiler's supply and return headers heated: burner "heating". */
  heatingHeated: boolean;
  /** The headers drawn moving: the water moves on the heating side (`movesOn`) and a circuit is
   * open or one is not known closed (W45, M1 and M2). The drawing ends the dashes at the last
   * circuit `moving`; with none moving, at the installation's last circuit. */
  heatingMoving: boolean;
  /** W45, M3: the boiler's pump drawn at work — its signal on, or, with no signal picked, while the
   * burner burns for heating or hot water. */
  pumpAtWork: boolean;
  /** W45, B1 but the burner's: now, **Calling for heat** is 0 with both its lists empty, Control
   * state's `unknown_zones` is an empty list and VT's helper is `off`. Anything missing or
   * unreadable is `false`: a room the plugin does not see might call. */
  noRoomCalls: boolean;
  /** W45, W1: why the boiler stands while rooms call — the Heat call's reason (as the cut-off's,
   * from the entity the call was read from), while **Calling for heat** is above 0; else `null`.
   * The burner's condition is the caller's. */
  stands: Stands | null;
  /** The tank's loop heated: burner "hot_water". */
  tankHeated: boolean;
  /** The tank's loop moving: the water moves on the hot-water side (`movesOn`). */
  tankMoving: boolean;
  /** Calling for heat there with a number as its state. */
  roomsKnown: boolean;
  /** In the installation's order, every circuit once. */
  circuits: CircuitHeat[];
}

const SIGNALS = ["flame", "dhw_active", "ch_active", "pump_running"] as const;
type SignalName = (typeof SIGNALS)[number];
const BOILER_TYPES = ["single_tank", "combi", "combi_tank", "single"];
const KINDS = ["floor", "radiator", "unknown"];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function has(map: Record<string, unknown>, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(map, key);
}

/** The entity id a map names for `key`: a non-empty string, else `null` (not picked). */
function idOf(map: unknown, key: string): string | null {
  if (!isRecord(map)) return null;
  const id = map[key];
  return typeof id === "string" && id !== "" ? id : null;
}

function entityOf(inputs: LiveInputs, id: string | null): HassEntity | undefined {
  return id == null || !isRecord(inputs.states) ? undefined : inputs.states[id];
}

function finiteNumber(state: unknown): boolean {
  return typeof state === "string" && state.trim() !== "" && Number.isFinite(Number(state));
}

/** R1: each of the four boiler signals as on, off, not known or not picked. */
function readSignals(inputs: LiveInputs, live: boolean): Record<SignalName, Reading> {
  const ids = SIGNALS.map((name) => idOf(inputs.installation.signals, name));
  // A mix-up the settings refuse, but a store from before or a hand edit may hold: one entity
  // for two signals feeds neither.
  const uses = new Map<string, number>();
  for (const id of ids) if (id != null) uses.set(id, (uses.get(id) ?? 0) + 1);
  // Signal problems says a signal stale or unavailable; always today's, so only for now.
  const problems = live ? entityOf(inputs, idOf(inputs.installation.entities, "signal_problems")) : undefined;
  const verdicts =
    problems && problems.state !== "unavailable" && problems.state !== "unknown" && isRecord(problems.attributes?.signals)
      ? problems.attributes.signals
      : null;
  const out = {} as Record<SignalName, Reading>;
  SIGNALS.forEach((name, k) => {
    const id = ids[k];
    if (id == null) {
      out[name] = "none";
      return;
    }
    const entity = entityOf(inputs, id);
    const state = entity?.state;
    if ((uses.get(id) ?? 0) > 1 || (state !== "on" && state !== "off")) {
      out[name] = "unknown";
    } else if (verdicts && has(verdicts, name) && verdicts[name] !== "ok") {
      out[name] = "unknown";
    } else {
      out[name] = state;
    }
  });
  return out;
}

/** The call: the plugin's "Heat call", else Control state's `heating` or `fallback`. */
function readCall(inputs: LiveInputs): Reading {
  const called = entityOf(inputs, idOf(inputs.installation.entities, "boiler_called"));
  if (called?.state === "on" || called?.state === "off") return called.state;
  const control = entityOf(inputs, idOf(inputs.installation.entities, "control_state"));
  if (control) {
    const code = control.state;
    if (code === "heating" || code === "fallback") return "on";
    if (typeof code !== "string" || code === "unavailable" || code === "unknown" || code === "") return "unknown";
    return "off";
  }
  return called ? "unknown" : "none";
}

/** W33: the call is off because the outdoor cut-off holds heating off while VT calls. The reason is
 * the one the call was read from: the Heat call's `call_reason`, else Control state's. Said only
 * where the call reads off and Control state's own status, where it gives one, agrees ("holding");
 * what the states do not give — the threshold, the outdoor value — stays `null`, never filled in. */
function readCutoff(inputs: LiveInputs, call: Reading): CutoffHeld | null {
  if (call !== "off") return null;
  const control = entityOf(inputs, idOf(inputs.installation.entities, "control_state"));
  if (callReason(inputs) !== "outdoor_cutoff") return null;
  const status = outdoorCutoff(control);
  if (status && status.status !== "holding") return null;
  return { threshold: status?.threshold ?? null, outdoor: status?.outdoor ?? null };
}

/** W61: the call is off because the limit of open valves holds heating off (R17's reasons). Said
 * only where the call reads off; the figures come from "Heating held" and the lock's alarm where
 * they hold them (`valvesHeld`), never guessed. Those two are not in the timeline, so a past
 * moment would show today's figures and names: there the reason alone is told. */
function readValves(inputs: LiveInputs, call: Reading, live: boolean): ValvesHeld | null {
  if (call !== "off") return null;
  const entities = inputs.installation.entities;
  return valvesHeld(
    callReason(inputs),
    live ? entityOf(inputs, idOf(entities, "heating_held")) : undefined,
    live ? entityOf(inputs, idOf(entities, "alarm_valves_not_known")) : undefined,
  );
}

/** The Heat call's `call_reason` as the call was read: from the Heat call where it reads on or
 * off, else from Control state. Whatever the entity holds — the caller tests it. */
function callReason(inputs: LiveInputs): unknown {
  const called = entityOf(inputs, idOf(inputs.installation.entities, "boiler_called"));
  const control = entityOf(inputs, idOf(inputs.installation.entities, "control_state"));
  return heatCallReason(called, control);
}

const STANDS: readonly string[] = ["below_threshold", "activation_delay", "boiler_fault"];

/** W45, W1: the reason the boiler stands while rooms call — only with the call off and
 * **Calling for heat** a number above 0; one of the three words, never another one. */
function readStands(inputs: LiveInputs, call: Reading, calling: number | null): Stands | null {
  if (call !== "off" || calling == null || !(calling > 0)) return null;
  const reason = callReason(inputs);
  return typeof reason === "string" && STANDS.includes(reason) ? (reason as Stands) : null;
}

/** An attribute that is a list of strings, else `null` (missing, no list, or an entry that is not
 * a string: unreadable). */
function stringList(value: unknown): string[] | null {
  if (!Array.isArray(value)) return null;
  return value.every((item) => typeof item === "string") ? (value as string[]) : null;
}

/** R2: the boiler surely has no hot water; a missing or malformed type or hot water is not it. */
function hasNoHotWater(boiler: unknown): boolean {
  if (!isRecord(boiler)) return false;
  const type = boiler.type;
  if (type === "single") return true;
  const known = typeof type === "string" && BOILER_TYPES.includes(type);
  return !known && boiler.dhw === "none";
}

function burnerOf(flame: Reading, dhw: Reading, ch: Reading, call: Reading, noHotWater: boolean): Burner {
  if (flame !== "on" && flame !== "off") return "unknown";
  if (flame === "off") {
    if (dhw === "on") return "hot_water_unlit";
    return call === "on" ? "waiting" : "idle";
  }
  if (dhw === "on") return "hot_water";
  if (dhw === "off") return ch === "off" ? "lit_unknown" : "heating";
  if (ch === "on") return "heating";
  if (ch === "off") return "lit_unknown";
  return noHotWater ? "heating" : "lit_unknown";
}

function valveOf(burner: Burner, dhw: Reading, noHotWater: boolean): ValveSide {
  if (dhw === "on") return "hot_water";
  return noHotWater || dhw === "off" || burner === "heating" ? "heating" : "unknown";
}

type Kind = "floor" | "radiator";

interface Room {
  id: string;
  kind: Kind;
}

function roomsOn(circuit: CircuitInfo): Room[] {
  if (!Array.isArray(circuit.zones)) return [];
  return circuit.zones.flatMap((zone) =>
    isRecord(zone) && typeof zone.entity_id === "string"
      ? [{ id: zone.entity_id, kind: (zone.emitter === "underfloor" ? "floor" : "radiator") as Kind }]
      : [],
  );
}

/** R3's `calling_emitters` read for a circuit: its kinds where the entry is a valid list (an
 * array of the words `floor`, `radiator`, `unknown`, each once at most, not empty); `null` where
 * the map or the entry is absent; `"bad"` where the entry is malformed. */
function emittersEntry(map: unknown, id: string): Set<string> | null | "bad" {
  if (!isRecord(map) || !has(map, id)) return null;
  const list = map[id];
  if (!Array.isArray(list) || list.length === 0) return "bad";
  const seen = new Set<string>();
  for (const item of list) {
    if (typeof item !== "string" || !KINDS.includes(item) || seen.has(item)) return "bad";
    seen.add(item);
  }
  return seen;
}

const CLOSED: BranchesNow = { radiator: "closed", floor: "closed" };
const UNKNOWN: BranchesNow = { radiator: "unknown", floor: "unknown" };

interface Rooms {
  open: Open;
  branches: BranchesNow;
  safetyClosed: boolean;
}

function circuitStateOf(
  burner: Burner,
  valve: ValveSide,
  pump: Reading,
  open: Open,
  roomsKnown: boolean,
): CircuitState {
  if (burner === "hot_water" || burner === "hot_water_unlit") return "none";
  if (burner === "waiting" || burner === "idle") {
    if (pump === "on" && valve === "heating") {
      if (open === "open") return "flows";
      if (open === "closed") return "bypass";
    }
    return "none";
  }
  if (burner === "heating") {
    if (open === "open") return pump === "off" ? "heat_unknown" : "heat";
    if (open === "closed") return pump === "on" ? "bypass" : "no_room";
    return roomsKnown ? "heat_unknown" : "rooms_unknown";
  }
  // Lit for what the boiler does not report, or the burner not seen.
  if (open === "open") return "heat_unknown";
  if (open === "closed") return pump === "on" && valve === "heating" ? "bypass" : "no_room";
  return roomsKnown ? "heat_unknown" : "rooms_unknown";
}

/** W35-D1, the one rule for water drawn moving on a side (the heating headers, or the tank's
 * loop): a pump signal picked and "on" says it moves where the valve sends the water; with no pump
 * signal picked it moves while the burner burns on that side; with a pump signal off or not known,
 * none is drawn moving, the flame burning or not. */
export function movesOn(side: "heating" | "hot_water", pump: Reading, burner: Burner, valve: ValveSide): boolean {
  if (pump === "on") return valve === side;
  if (pump === "none") return burner === side && valve === side;
  return false;
}

/** R1–R4: the boiler now, from the states (`live`: now, else a past moment's). */
export function boilerNow(inputs: LiveInputs, live: boolean): BoilerNow {
  const { installation } = inputs;
  const signals = readSignals(inputs, live);
  const call = readCall(inputs);
  const flame = signals.flame;
  const hotWater = signals.dhw_active;
  const chMode = signals.ch_active;
  const pump = signals.pump_running;
  const noHotWater = hasNoHotWater(installation.boiler);
  const burner = burnerOf(flame, hotWater, chMode, call, noHotWater);
  const valve = valveOf(burner, hotWater, noHotWater);
  const heatingHeated = burner === "heating";
  const tankHeated = burner === "hot_water";
  // Water moves on the heating side; whether the headers are drawn so also needs a circuit that is
  // open or not known closed (W45), settled once the circuits are read.
  const movesHeating = movesOn("heating", pump, burner, valve);
  const tankMoving = movesOn("hot_water", pump, burner, valve);

  // The rooms: "Calling for heat" with a number as its state.
  const entities = installation.entities;
  const demand = entityOf(inputs, idOf(entities, "demand_count"));
  const roomsKnown = demand != null && finiteNumber(demand.state);
  const calling = roomsKnown ? Number(demand.state) : null;
  // W45: Control state's rooms not known now. Read only now (a past moment does not hold it) and
  // only from a Control state that is there; a list that cannot be read is `null`.
  const controlState = entityOf(inputs, idOf(entities, "control_state"));
  const controlReadable =
    controlState != null &&
    typeof controlState.state === "string" &&
    !["", "unavailable", "unknown"].includes(controlState.state);
  const unknownRooms = controlReadable ? stringList(controlState.attributes?.unknown_zones) : null;
  const infos = Array.isArray(installation.circuits) ? installation.circuits : [];
  const ids = new Set(infos.map((c) => c.id));
  const attributes = demand?.attributes ?? {};
  const named = new Set<string>();
  if (Array.isArray(attributes.calling_circuits)) {
    for (const id of attributes.calling_circuits) if (typeof id === "string" && ids.has(id)) named.add(id);
  }
  const zones = Array.isArray(attributes.calling_zones)
    ? new Set(attributes.calling_zones.filter((z): z is string => typeof z === "string"))
    : null;
  // How many circuits list each room: a room on more than one is split by its devices.
  const listed = new Map<string, number>();
  for (const info of infos) {
    for (const id of new Set(roomsOn(info).map((room) => room.id))) listed.set(id, (listed.get(id) ?? 0) + 1);
  }
  const split = (room: Room) => (listed.get(room.id) ?? 0) > 1;

  // I28.5: a mixing valve the plugin closed for safety lets no water into its circuit — unless it
  // does not close, or its controller takes no value low enough to close it (`no_value`, W41).
  const drives = mixingNow(inputs.states[idOf(entities, "control_state") ?? ""]);

  function roomsOf(info: CircuitInfo): Rooms {
    const members = roomsOn(info);
    const feedsBoth = members.some((r) => r.kind === "floor") && members.some((r) => r.kind === "radiator");
    const single: Kind = members.some((r) => r.kind === "floor") ? "floor" : "radiator";
    const result = (open: Open, detail: BranchesNow | null, safetyClosed = false): Rooms => {
      if (open === "closed") return { open, branches: CLOSED, safetyClosed };
      if (feedsBoth) return { open, branches: detail ?? UNKNOWN, safetyClosed };
      const mine = open;
      return {
        open,
        branches: single === "floor" ? { radiator: "closed", floor: mine } : { radiator: mine, floor: "closed" },
        safetyClosed,
      };
    };
    // A mixing valve closed for safety (rule 1 below); its mark is kept whatever the rooms say.
    let safetyClosed = false;
    if (isMixing(info)) {
      const now = mixingFor(drives, info.id);
      const closed = now != null && (now.state === "safety" || now.safety != null);
      safetyClosed = closed && !now.notClosing && now.state !== "no_value";
    }
    // Rooms not known: every circuit not known, whatever the safety close says.
    if (!roomsKnown) return result("unknown", null, safetyClosed);
    // 1. A mixing valve closed for safety.
    if (safetyClosed) return result("closed", null, true);
    // 2. Not named by the plugin: closed, whatever the rest say.
    if (!named.has(info.id)) return result("closed", null);
    // 3. The kinds the plugin recorded.
    const kinds = emittersEntry(attributes.calling_emitters, info.id);
    if (kinds instanceof Set) {
      const open: Open = kinds.has("floor") || kinds.has("radiator") ? "open" : "unknown";
      const branch = (kind: Kind): Open => (kinds.has(kind) ? open : kinds.has("unknown") ? "unknown" : "closed");
      return result(open, { radiator: branch("radiator"), floor: branch("floor") });
    }
    // 4. The rooms calling now, with their kinds, where the plugin lists them. An entry of the
    // kinds that is malformed is never trusted: the circuit is read from here on, its branches
    // not known.
    if (zones) {
      const calling = members.filter((r) => zones.has(r.id));
      const whole = calling.filter((r) => !split(r));
      const open: Open = whole.length ? "open" : "unknown";
      const branch = (kind: Kind): Open =>
        whole.some((r) => r.kind === kind) ? "open" : calling.length === whole.length && calling.length > 0 ? "closed" : "unknown";
      return result(open, kinds === "bad" ? null : { radiator: branch("radiator"), floor: branch("floor") });
    }
    // 5. A past moment without either: open unless a split room could be the one calling.
    return result(members.some(split) ? "unknown" : "open", null);
  }

  // W45, K: a circuit is known closed where the plugin closed its mixing valve for safety. Else it
  // is, where the rooms are known, not open, `calling_circuits` can be read and does not name it,
  // and no room on it is in Control state's `unknown_zones` (read only now; a past moment goes by
  // the recorded circuits). A room that no circuit on this page lists, and that is named as calling
  // or (now) as not known, may send water to a circuit the page does not draw. Then no circuit is
  // known closed, and the headers move as for a room not known (W45-D1, b). Such a room shows up
  // where one was added while the page stayed open, or is on no circuit. A `calling_zones` that is
  // there but cannot be read counts the same; one that is missing does not.
  const callingCircuits = stringList(attributes.calling_circuits);
  const callingRooms = stringList(attributes.calling_zones);
  const callingZonesBad = callingRooms == null && attributes.calling_zones != null;
  const unlistedRoomNamed =
    callingZonesBad ||
    (callingRooms ?? []).some((id) => !listed.has(id)) ||
    (live && (unknownRooms ?? []).some((id) => !listed.has(id)));
  function knownClosedOf(info: CircuitInfo, rooms: Rooms): boolean {
    if (rooms.safetyClosed) return true;
    if (unlistedRoomNamed) return false;
    if (!roomsKnown || rooms.open === "open" || callingCircuits == null || callingCircuits.includes(info.id)) return false;
    if (!live) return true; // a past moment: the recorded circuits decide
    return unknownRooms != null && !roomsOn(info).some((room) => unknownRooms.includes(room.id));
  }

  // W9: a valve held open for the boiler's pump lets the water through, though its room calls no
  // more. Only now; none while the rooms are not known, and none on two circuits (`roomsHeldOpen`).
  const heldRooms = live ? roomsHeldOpen(installation, inputs.states) : new Set<string>();
  function withHeld(info: CircuitInfo, rooms: Rooms): Rooms & { heldOpen?: Record<Kind, boolean> } {
    const held = rooms.safetyClosed ? [] : roomsOn(info).filter((room) => heldRooms.has(room.id));
    const only = (kind: Kind) => rooms.branches[kind] !== "open" && held.some((room) => room.kind === kind);
    const heldOpen = { radiator: only("radiator"), floor: only("floor") };
    if (!heldOpen.radiator && !heldOpen.floor) return rooms;
    const branch = (kind: Kind): Open => (heldOpen[kind] ? "open" : rooms.branches[kind]);
    return { ...rooms, open: "open", branches: { radiator: branch("radiator"), floor: branch("floor") }, heldOpen };
  }

  const seen = new Set<string>();
  const circuits: CircuitHeat[] = [];
  for (const info of infos) {
    if (seen.has(info.id)) continue;
    seen.add(info.id);
    const called = roomsOf(info);
    const rooms = withHeld(info, called);
    // By the rooms that call; where none does, a valve held open says why its circuit is open.
    const state =
      rooms.heldOpen && called.open === "closed"
        ? "held_open"
        : circuitStateOf(burner, valve, pump, called.open, roomsKnown);
    circuits.push({
      id: info.id,
      open: rooms.open,
      branches: rooms.branches,
      ...(rooms.heldOpen ? { heldOpen: rooms.heldOpen } : {}),
      safetyClosed: rooms.safetyClosed,
      state,
      heated: state === "heat",
      // Water moves into the circuit only where it moves on the heating side (`movesOn`) and a
      // room device is open.
      moving: movesHeating && rooms.open === "open",
      knownClosed: knownClosedOf(info, rooms),
    });
  }
  // W45, M1 and M2: the headers move where the water moves and some circuit is open or not known
  // closed; with every circuit known closed (or none at all) nothing moves on the heating side.
  const heatingMoving = movesHeating && circuits.some((c) => c.open === "open" || !c.knownClosed);

  // W45, B1: no room calls — only now, with every reading there and empty, and VT's helper off.
  const helperId = installation.heat_demand;
  const helper = entityOf(inputs, typeof helperId === "string" && helperId !== "" ? helperId : null);
  const noRoomCalls =
    live &&
    calling === 0 &&
    stringList(attributes.calling_zones)?.length === 0 &&
    callingCircuits?.length === 0 &&
    unknownRooms?.length === 0 &&
    helper?.state === "off";

  return {
    live,
    call,
    flame,
    hotWater,
    chMode,
    pump,
    pumpOffered: installation.pump_offered !== false,
    noHotWater,
    cutoff: readCutoff(inputs, call),
    valves: readValves(inputs, call, live),
    burner,
    valve,
    heatingHeated,
    heatingMoving,
    // M3: green with the signal on, or, with no signal picked, while the burner burns (the water
    // moves through the boiler on either side), whatever the circuits do.
    pumpAtWork: pump === "on" || movesHeating || tankMoving,
    noRoomCalls,
    stands: readStands(inputs, call, calling),
    tankHeated,
    tankMoving,
    roomsKnown,
    circuits,
  };
}

/** R5: the flame icon and the status line's class. */
export function heatStateOf(now: BoilerNow): HeatState {
  switch (now.burner) {
    case "heating":
    case "hot_water":
    case "lit_unknown":
      return "burning";
    case "waiting":
      return "called";
    case "unknown":
      return now.call === "on" ? "called_unknown" : "unknown";
    default:
      return "off"; // hot water with the burner not lit, idle
  }
}
