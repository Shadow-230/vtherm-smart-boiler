// The hydraulic schematic (docs/en/development/plans/plan-i10-boiler-page.md, I10.3b), drawn from the
// entry's settings — the boiler's hot water, the circuits and their emitters — so it fits any
// installation, and coloured by what the boiler does now (`boiler-now.ts`, plan-w31-boiler-now.md): the
// water is heated only while the burner burns for heating, moves while the burner burns on that
// side (or, where the user picked a pump signal, as it says: `movesOn`), and goes into a circuit
// only while a room device in it is open as the plugin counts them — the headers' dashes end at the
// last circuit the water enters, and with every circuit known closed none are drawn, only the pump's
// green mark (plan-w45-boiler-now-no-call.md); nothing of VT (plan-i12-vtherm-api.md, decision 6).
// Pure: the card draws the paths
// and labels this returns. Coordinates are in a box 500 high (y 70–570) and
// as wide as what it holds (`viewBoxOf`): the boiler, the tank where there is one, then the
// circuits — 1000 wide (x 0–1000) with a tank and four or five circuits, narrower with fewer, so
// the parts stay close together and the drawing grows with the circuits (U4, the owner,
// 2026-12-07: one boiler and one radiator drawn far apart, the middle empty).
import { circuitWaterNow, waterNowWords } from "./circuit-groups";
import { circuitName } from "./circuit-name";
import { formatNumber, formatTemperature, numberOf } from "./format";
import { entityCelsius } from "./units";
import { boilerNow, type BoilerNow, type Burner, type CircuitState } from "./boiler-now";
import type { LiveInputs } from "./live";
import { isMixing, mixingDetail, mixingFor, mixingNow, mixingSettings, ownWater, waterReading } from "./mixing";
import { secondCircuitNow, secondDetail } from "./second-circuit";
import type { CircuitInfo, Installation } from "./types";
import type { ValveReason } from "./valves";
import { waterSource } from "./water-source";

export type HotWater = "tank" | "instant" | "none";
/** I28: `plugin_valve`, a mixing valve the plugin runs. */
export type CircuitKind = "direct" | "fixed_valve" | "other" | "boiler_mixed" | "plugin_valve";
export type Emitter = "radiator" | "floor";

/** The largest box: a tank and four or five circuits. */
export const VIEW_BOX = { x: 0, y: 70, width: 1000, height: 500 };
export type ViewBox = typeof VIEW_BOX;
const CIRCUITS_FROM = 440; // right of the tank's water: the circuits start here
const CIRCUITS_FROM_NO_TANK = 320; // without a tank: right of the boiler's pump
const CIRCUITS_WIDTH = 540; // the most the circuits take: four or five share it
const SHARE_MAX = 180; // a circuit's share of the width at most: one to three take this each
const RIGHT_MARGIN = 20; // right of the last circuit's share
const INSTANT_MARGIN = 60; // left of the boiler: the words at a combi's hot water
const SUPPLY_Y = 150;
const RETURN_Y = 470;
// The tank's own water (I14): thin pipes joined to the tank's right wall, out to x 416 — short of
// the circuits up to five of them, whatever their kind — hot out at the top, cold in near the
// bottom, both well clear of the heating's supply and return.
const TANK_WALL = 345;
const TAP_END = 416;
const HOT_Y = 216;
const COLD_Y = 396;
// The boiler's own pump on its supply, between the boiler and the hot-water valve (I15, decision
// 11; the owner, 2026-11-30): drawn for every boiler — a combi's and one without hot water too, for
// one look — between the boiler's body (to x 210) and the valve's left port (from x 289).
const BOILER_PUMP_X = 245;
// A circuit's own pump on its supply, where it has one, and a mixer's three-way valve above it.
const PUMP_Y = 252;
const VALVE_Y = 205;
// A circuit that feeds both radiators and underfloor rooms (I14.16, N31; the owner, 2026-11-30):
// its supply splits at a tee into two parallel branches, a radiator on the left and
// a floor loop on the right with a clear gap between them; each returns on its own, and the two
// returns join the circuit's return above a mixer's bypass (y 432). The two are shorter than a
// single emitter, so each one's name fits under it, above the returns. The tee sits well above the
// two, 37 over where they take their water and 43 over the radiator's bars, so the water clearly
// comes down into them (the owner's "variant B", 2026-11-30). Behind a mixer, its pump and its
// valve sit higher to make room, in the free space below the supply pipe; straight from the boiler
// it has no pump of its own (I15). A circuit feeding one kind keeps them where they were.
const TEE_Y = 255;
const BRANCH_PUMP_Y = 230; // 25 above the tee, as before
const BRANCH_VALVE_Y = 185; // halfway between the supply pipe and the pump: about 20 clear of each
const BRANCH_TOP = 292; // where the two take their water
const BRANCH_BOTTOM = 368; // where they give it back
const COLLECTOR_Y = 414; // where their returns join
const BRANCH_GAP = 32; // the least room between the two
const BRANCH_SPAN = 180; // the most the two and their gap take, in a wide share of the width
const BRANCH_INSET = 11; // each name's outer end, in from its branch's outer side
// Each circuit keeps all it draws inside its share of the width (the owner, 2026-11-30: with five,
// a mixer's bypass ran into the return of the circuit on its left): its emitters 4 in from either
// side, a mixer's bypass 2 in from the left, so two circuits side by side stay 6 apart at least.
const SLOT_MARGIN = 4;
const BYPASS_MARGIN = 2;
const BYPASS = 68; // a mixer's bypass, left of its circuit's centre, where its share has the room
const BYPASS_CLEAR = 6; // a mixer's emitters, clear of its bypass
// Each circuit's name and how it is fed: one block hanging under the return pipe (y 470, 7 wide),
// as wide as the circuit's share of the width less this, so two side by side keep it apart.
const NAMES_Y = 478;
// I30: a circuit's own return, left of its return pipe, between a mixer's bypass (y 432) and the
// main return (y 470).
const CIRCUIT_RETURN_Y = 448;
const NAMES_GAP = 8;

export interface Paths {
  body: string;
  gray: string;
  blue: string;
  red: string;
  mix: string;
  /** The house's hot and cold water at the tank: its own thin pipes, never moving. */
  tapHot: string;
  tapCold: string;
  coilOn: string;
  coilOff: string;
  floorOn: string;
  floorOff: string;
  radOn: string;
  radOff: string;
  /** A circuit feeding both: its radiator and its floor, in paths of their own, so each keeps its
   * colours from its supply to its return. */
  branchRadOn: string;
  branchRadOff: string;
  branchFloorOn: string;
  branchFloorOff: string;
  flow: string;
  arrRed: string;
  arrBlue: string;
  valveOn: string;
  valveOff: string;
  /** I28.5: a mixing valve closed for safety, or one that does not close — only where one is. */
  valveWarn?: string;
  pumps: string;
  pumpOn: string;
  pumpOff: string;
}

export interface CircuitDraw {
  id: string;
  name: string;
  kind: CircuitKind;
  /** It has a pump of its own besides the boiler's (`ownPump`). */
  pump: boolean;
  /** What the circuit feeds: one kind, or a radiator and a floor side by side (I14.16, N31). */
  emitters: Emitter[];
  /** A circuit feeding both: where its radiator and its floor are drawn. */
  branches?: Branches;
  /** R4: what the circuit does now; `active` is true only for "heat". */
  state: CircuitState;
  active: boolean;
  cx: number;
  /** The leftmost x its drawing reaches, its strokes included. */
  left: number;
  setting: number | null;
  need: number | null;
  /** I28.5: a mixing valve the plugin runs — only on such a circuit, once `schematicView` has
   * read what its drive does. */
  mixing?: MixingView;
  /** W32: a circuit the boiler mixes itself, in words, and what needs the user's eye — only where
   * Control state says what it does (`second-circuit.ts`). */
  second?: { fed: string; warning: string | null };
  /** I30: a circuit's own supply (where the plugin does not run its valve) and return, in words,
   * for the narrow card's list; absent for a circuit fed straight from the boiler. */
  water?: string;
  /** W32 (R8): the boiler's water is set for this circuit now ("calling"), or held for it after
   * the last call ("held"), or for its floor rooms alone, in words; absent otherwise, and for a
   * past moment (`circuit-groups.ts`). */
  waterNow?: WaterNow;
}

/** W32: whether the boiler's water is set or held for a circuit now, in words, and in a few for
 * under the drawing. */
export interface WaterNow {
  basis: "calling" | "held";
  text: string;
  brief: string;
}

/** I28.5: a mixing valve the plugin runs, in words: how the circuit is fed with its target, the
 * mixed water, the drive's command and its state where Control state says them, and what needs
 * the user's eye — a safety close, a valve that does not close, a write that failed; the mixed
 * water (°C, `null` where not known) and whether Control state says anything of it (`live`). */
export interface MixingView {
  fed: string;
  parts: string[];
  /** I29.5: the parts the drawing writes under the circuit while the mixed water stands at its
   * valve — without it, and without A's command where it is the setpoint. */
  brief: string[];
  warning: string | null;
  mixed: number | null;
  live: boolean;
}

/** The two emitters of a circuit feeding both: each one's left and right x, its strokes and its
 * branch's outer pipe included. */
export interface Branches {
  radiator: [number, number];
  floor: [number, number];
}

export interface Label {
  /** "text" beside the drawing, "inside" on the boiler's light body, "value" a measured value. */
  kind: "text" | "inside" | "value";
  x: number;
  y: number;
  text: string;
  /** Left out of a narrow card, where it would overlap: the list below names the circuits. */
  minor?: boolean;
  /** Ends at `x` instead of centring on it: a label left of the boiler never reaches its body. */
  end?: boolean;
  /** Starts at `x` instead of centring on it. */
  start?: boolean;
  /** A value standing on `y` instead of centring on it: the flow's badge over the boiler's pump,
   * clear of it at any width (I15). */
  above?: boolean;
  /** Smaller than the other words: an emitter's name under it, and the circuits' names with four
   * or five circuits. */
  small?: boolean;
  /** A value's name, shown above it as one block, so the two cannot overlap at any width. */
  caption?: string;
  /** Wraps to the boiler's width: its state, which can be long. */
  wrap?: boolean;
  /** A pipe's name right of the tank: starts at `x`, hangs below `y` or stands on it, and wraps
   * to `room`, the width free between the tank and the circuits. */
  pipe?: "below" | "above";
  /** The width it wraps to, in the drawing's units. */
  room?: number;
  /** How a circuit is fed, under its name (`text`): one block hanging from `y`, centred on `x` and
   * wrapping to `room`, the circuit's share of the width. A name past two lines, or this past
   * three (four, `small`), is cut with an ellipsis, as is a word wider than the share; the whole
   * text is the block's tooltip. */
  detail?: string;
  /** F38: the whole of `detail` for the tooltip, where the block says it in shorter words. */
  full?: string;
  /** W32: the boiler's water is set or held for this circuit now: a line of its own under
   * `detail`, its whole words in the tooltip. */
  waterNow?: WaterNow;
  /** W9: no room on this circuit calls, and a valve there is held open for the boiler's pump, in
   * words: a line of its own under `detail`. */
  heldOpen?: string;
}

export interface Schematic {
  paths: Paths;
  circuits: CircuitDraw[];
  hotWater: HotWater;
  /** What the boiler does now, as the drawing, the status and the lists all read it. */
  now: BoilerNow;
  labels: Label[];
  /** The flame is lit (the signal says on): whatever it burns for. */
  flame: boolean;
  /** The drawing's box, as wide as what it holds (`viewBoxOf`). */
  box: ViewBox;
  /** I28.5: what needs the user's eye on a mixing valve, by circuit, in words: a safety close and
   * its cause, a valve that does not close, a write that failed. None without one. */
  warnings: { id: string; name: string; text: string }[];
}

export function hotWaterOf(boiler: Installation["boiler"]): HotWater {
  switch (boiler.type) {
    case "single_tank":
      return "tank";
    case "combi":
    case "combi_tank": // its tank is inside the boiler: drawn as the boiler's own hot water
      return "instant";
    case "single":
      return "none";
  }
  return boiler.dhw === "storage" ? "tank" : boiler.dhw === "combi" ? "instant" : "none";
}

export function circuitKind(circuit: Pick<CircuitInfo, "control">): CircuitKind {
  switch (circuit.control) {
    case "passive_fixed":
      return "fixed_valve";
    case "separate":
      return "other";
    case "through_boiler":
      return "boiler_mixed";
    case "mixing_valve":
      return "plugin_valve";
    default:
      return "direct";
  }
}

export { circuitName };

/** A circuit as the user knows it (U2, the owner, 2026-12-07: "Circuit: 1"): its own name, else
 * — named by its number in the settings ("1") — "Circuit 1" and how its water is made, in the
 * settings' words for an unnamed circuit ("Circuit 1 · straight from the boiler"). Without its
 * control (an older answer) "Circuit 1" alone. */
export function circuitTitle(
  name: string,
  control: CircuitInfo["control"] | null | undefined,
  t: (key: string, values?: Record<string, string>) => string,
): string {
  if (!/^\d+$/.test(name)) return name;
  if (!control) return t("schematic.circuit_number", { number: name });
  const kind = circuitKind({ control });
  // A thermostatic valve's setting is the schematic's to show; here only what it is.
  const fed = kind === "fixed_valve" ? t("schematic.fixed_valve", { value: "" }).trim() : t(`schematic.${kind}`);
  return t("settings.circuit_unnamed", { number: name, kind: fed });
}

/** Whether a circuit has a pump of its own besides the boiler's (I15, decision 11; the owner,
 * 2026-11-30): a circuit behind a mixer has one before it, radiators and underfloor alike; one
 * straight from the boiler only where it feeds underfloor rooms alone — radiators, or both kinds
 * on one circuit (its tee into the two branches), take the boiler's pump only. A circuit behind a
 * fixed thermostatic valve or another automation's mixer is drawn with its mixer, and so with its
 * pump, as before. With one circuit (`alone`) there is one pump, the boiler's, whatever the circuit
 * (the owner, 2026-12-01). */
export function ownPump(kind: CircuitKind, emitters: Emitter[], alone = false): boolean {
  if (alone) return false;
  if (kind !== "direct") return true;
  return emitters.length === 1 && emitters[0] === "floor";
}

/** What a circuit's rooms are heated by: underfloor rooms draw a floor, the others (radiators,
 * convectors) a radiator; a circuit with both draws both (I14.16, N31). A circuit whose rooms
 * are not known yet draws a radiator. */
export function emittersOf(circuit: CircuitInfo): Emitter[] {
  const floor = circuit.zones.some((zone) => zone.emitter === "underfloor");
  const other = circuit.zones.some((zone) => zone.emitter !== "underfloor");
  return floor && other ? ["radiator", "floor"] : floor ? ["floor"] : ["radiator"];
}

/** R4: the words key of a circuit's state, in the drawing's narrow list, Boiler now's circuits and
 * their pills. Only "heat" says the circuit takes heat. */
export function circuitWords(state: CircuitState): string {
  switch (state) {
    case "heat":
      return "schematic.takes_heat";
    case "flows":
      return "schematic.circulates_not_heated";
    case "bypass":
      return "schematic.circulates_no_room";
    case "no_room":
      return "schematic.no_room_takes_heat";
    case "rooms_unknown":
      return "schematic.rooms_unknown";
    case "heat_unknown":
      return "schematic.heat_unknown";
    case "held_open":
      return "schematic.held_open";
    default:
      return "schematic.no_heat";
  }
}

/** W61: the drawing's words while the limit of open valves holds heating off, by its reason. */
const HELD_VALVES: Record<ValveReason, string> = {
  valves_too_closed: "schematic.held_valves",
  valves_not_known: "schematic.held_locked",
  small_rooms_wait: "schematic.held_small", // W66: a room too small to heat alone waits for others
  valves_opening: "schematic.held_opening",
  least_pause: "schematic.held_pause", // W4: the least pause after heating, the plugin's other hold
  only_held_valves: "schematic.held_only", // W9: no room calls but those with a valve held open
};

/** R5: the boiler's words inside the drawing, by what the burner does and the call. W45: "burning ·
 * no room calls" only where `noRoomCalls` says so (B1), "idle · the pump runs" while the pump
 * signal is on and the burner idle (B2) — the cut-off's own words first, then the limit of open
 * valves' (W61). */
export function boilerWords(now: BoilerNow): string {
  const words: Record<Burner, string> = {
    heating: now.noRoomCalls ? "schematic.burning_no_call" : "schematic.burning_heating",
    hot_water: "schematic.burning_hot_water",
    lit_unknown: "schematic.burning_unknown",
    hot_water_unlit: "schematic.hot_water_unlit",
    waiting: "schematic.called",
    // W33: VT calls and the outdoor cut-off holds heating off — not "called, the burner waits".
    // W61: likewise where the plugin's own limit of open valves holds heating off.
    idle: now.cutoff
      ? "schematic.held_cutoff"
      : now.valves
        ? HELD_VALVES[now.valves.reason]
        : now.pump === "on"
          ? "schematic.idle_pump"
          : "schematic.idle",
    unknown: now.call === "on" ? "schematic.called_burner_unknown" : "schematic.burner_unknown",
  };
  return words[now.burner];
}

/** R6: the legend's words — the grey entry (the burner known, or not seen); what the dashes and the
 * green marks mean (`moving`: with a pump signal on or off, and with none picked, where they follow
 * the burner; null when the pump is not known now, since nothing is drawn moving); and a notice
 * beneath (`note`: no pump signal picked — a relay's own wording where the settings do not offer
 * one (O10) —, or the signal not known now), null when there is none. */
export function legendWords(now: BoilerNow): { still: string; moving: string | null; note: string | null } {
  const seen = now.burner !== "unknown" && now.burner !== "lit_unknown";
  return {
    still: seen ? "schematic.legend_idle" : "schematic.legend_heat_unknown",
    moving: now.pump === "unknown" ? null : "schematic.legend_moving",
    note:
      now.pump === "none"
        ? now.pumpOffered
          ? "schematic.legend_no_pump"
          : "schematic.legend_no_pump_relay"
        : now.pump === "unknown"
          ? "schematic.legend_pump_unknown"
          : null,
  };
}

function circle(x: number, y: number, r: number): string {
  return `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
}

type Port = "left" | "right" | "top" | "bottom";

function valvePort(x: number, y: number, port: Port): string {
  const s = 11;
  const h = s * 0.75;
  switch (port) {
    case "left":
      return `M${x - s} ${y - h}L${x} ${y}L${x - s} ${y + h}Z`;
    case "right":
      return `M${x + s} ${y - h}L${x} ${y}L${x + s} ${y + h}Z`;
    case "top":
      return `M${x - h} ${y - s}L${x} ${y}L${x + h} ${y - s}Z`;
    case "bottom":
      return `M${x - h} ${y + s}L${x} ${y}L${x + h} ${y + s}Z`;
  }
}

function emptyPaths(): Paths {
  return {
    body: "", gray: "", blue: "", red: "", mix: "", tapHot: "", tapCold: "", coilOn: "",
    coilOff: "", floorOn: "", floorOff: "", radOn: "", radOff: "", flow: "", arrRed: "",
    arrBlue: "", valveOn: "", valveOff: "", pumps: "", pumpOn: "", pumpOff: "", branchRadOn: "",
    branchRadOff: "", branchFloorOn: "", branchFloorOff: "",
  };
}

/** How a radiator is drawn: its bars' top and bottom, each bar's width, and its paths. */
interface RadiatorShape {
  top: number;
  bottom: number;
  bar: number;
  on: "radOn" | "branchRadOn";
  off: "radOff" | "branchRadOff";
}

const RADIATOR: RadiatorShape = { top: 296, bottom: 384, bar: 10, on: "radOn", off: "radOff" };

/** A radiator centred on `x`, `half` wide each side, between its supply (y 290) and return
 * (y 390) headers: its bars in the heated colours while it is `on` (heated), and while water
 * moves into it (`moving`) a mark running down each, as the pipes have. */
function drawRadiator(
  p: Paths,
  x: number,
  half: number,
  on: boolean,
  moving: boolean,
  shape = RADIATOR,
): void {
  const width = 2 * half;
  const bars = Math.max(3, Math.round((width - shape.bar) / (shape.bar + 4.6)) + 1);
  const spacing = (width - shape.bar) / (bars - 1);
  for (let bar = 0; bar < bars; bar++) {
    const left = x - half + bar * spacing;
    p[on ? shape.on : shape.off] +=
      `M${left.toFixed(1)} ${shape.top}h${shape.bar}v${shape.bottom - shape.top}h${-shape.bar}Z`;
    if (moving) p.flow += `M${(left + shape.bar / 2).toFixed(1)} ${shape.top + 4}V${shape.bottom - 4}`;
  }
}

/** An underfloor loop centred on `x`, `half` wide each side, from `from` on the supply header to
 * `to` on the return header; in the heated colours while it is `on`, moving while water moves
 * into it. */
function drawFloor(
  p: Paths,
  x: number,
  half: number,
  from: number,
  to: number,
  on: boolean,
  moving: boolean,
): void {
  const loop = `M${from} 290V300H${x + half}V318H${x - half}V336H${x + half}V354H${x - half}V372H${to}V390`;
  p[on ? "floorOn" : "floorOff"] += loop;
  if (moving) p.flow += loop;
}

/** A floor loop between the x `left` and `right`, from BRANCH_TOP to BRANCH_BOTTOM, coming in and
 * going out on its right — the outer side of a circuit feeding both; in the heated colours while
 * it is `on`, moving while water moves into it. */
function drawBranchFloor(p: Paths, left: number, right: number, on: boolean, moving: boolean): void {
  let loop = `M${right} ${BRANCH_TOP}`;
  [300, 317, 334, 351].forEach((y, k) => {
    loop += `V${y}H${k % 2 ? right : left}`;
  });
  loop += `V${BRANCH_BOTTOM}`;
  p[on ? "branchFloorOn" : "branchFloorOff"] += loop;
  if (moving) p.flow += loop;
}

/** Where a mixer's bypass rises: 68 left of its circuit's centre, or, where its share of the width
 * is narrower (four or five circuits), at the left of its share — no longer in the next one's,
 * where it ran into that circuit's return. Its pump, 25 left of the centre, stays clear of it. */
function bypassOf(cx: number, width: number): number {
  return cx - Math.min(BYPASS, width / 2 - BYPASS_MARGIN - 3.5);
}

/** Where a circuit feeding one kind draws its emitter: its centre and its half width, strokes left
 * out. Where it has always been while it fits between its mixer's bypass and the side of its share
 * of the width; else (five circuits behind a mixer) moved right and, a floor, a little narrower. */
function emitterOf(emitter: Emitter, kind: CircuitKind, cx: number, width: number): { x: number; half: number } {
  const [x, half, stroke] = emitter === "radiator" ? [cx + 0.5, 41.5, 0.5] : [cx, 42, 3];
  const from = kind === "direct" ? cx - width / 2 + SLOT_MARGIN : bypassOf(cx, width) + 3.5 + BYPASS_CLEAR;
  const to = cx + width / 2 - SLOT_MARGIN;
  if (x - half - stroke >= from && x + half + stroke <= to) return { x, half };
  const fits = Math.min(half, (to - from) / 2 - stroke);
  return { x: Math.min(Math.max(x, from + fits + stroke), to - fits - stroke), half: fits };
}

/** Where a circuit feeding both draws its radiator and its floor: inside its share of the width,
 * clear of its own mixer's bypass, at least BRANCH_GAP apart — in a narrow share both smaller. */
function branchesOf(kind: CircuitKind, cx: number, width: number): Branches {
  let left = Math.max(cx - width / 2 + SLOT_MARGIN, cx - BRANCH_SPAN / 2);
  if (kind !== "direct") left = Math.max(left, bypassOf(cx, width) + 3.5 + BYPASS_CLEAR);
  const right = Math.min(cx + width / 2 - SLOT_MARGIN, left + BRANCH_SPAN);
  const gap = Math.min(44, Math.max(BRANCH_GAP, (right - left) / 4)); // a quarter, 32–44
  const each = (right - left - gap) / 2;
  return { radiator: [left, left + each], floor: [right - each, right] };
}

/** Where a circuit's return goes down to the boiler's: at x + 35 — for a circuit feeding both, at
 * its floor's outer pipe if that comes first. */
function returnOf(c: CircuitDraw): number {
  return c.branches ? Math.min(c.cx + 35, c.branches.floor[1] - 3.5) : c.cx + 35;
}

/** The leftmost x a circuit's drawing reaches, its strokes included: a mixer's bypass, else its
 * emitters, or its pump where it has one, else its supply pipe. */
function leftOf(
  kind: CircuitKind,
  emitters: Emitter[],
  cx: number,
  width: number,
  alone: boolean,
  branches?: Branches,
): number {
  const supply = ownPump(kind, emitters, alone) ? cx - 25 - 13.75 : cx - 25 - 3.5;
  if (kind !== "direct") return bypassOf(cx, width) - 3.5;
  if (branches) return Math.min(supply, branches.radiator[0]);
  const { x, half } = emitterOf(emitters[0], kind, cx, width);
  return Math.min(supply, emitters[0] === "radiator" ? x - half - 0.5 : x - half - 3);
}

/** Where the circuits are drawn: from the tank's water, or the boiler's pump where there is no
 * tank, each in its share of the width — 180 for one to three circuits, the 540 shared by four or
 * five. */
function circuitsArea(installation: Installation): { from: number; share: number; count: number } {
  const count = Math.max(1, installation.circuits.length);
  const from = hotWaterOf(installation.boiler) === "tank" ? CIRCUITS_FROM : CIRCUITS_FROM_NO_TANK;
  return { from, share: Math.min(SHARE_MAX, CIRCUITS_WIDTH / count), count };
}

/** The drawing's box: from the boiler's left (with room for the words at a combi's hot water) to
 * the last circuit's share and a margin — as wide as what it holds, never wider than VIEW_BOX. */
export function viewBoxOf(installation: Installation): ViewBox {
  const { from, share, count } = circuitsArea(installation);
  const x = hotWaterOf(installation.boiler) === "instant" ? -INSTANT_MARGIN : 0;
  return { x, y: VIEW_BOX.y, width: from + share * count + RIGHT_MARGIN - x, height: VIEW_BOX.height };
}

/** The pipes, the boiler, the tank, the valves, the pumps and the emitters as `now` says the
 * boiler is: heated colours only where the burner heats that water, the dashes and the green
 * pumps and valves only where the water moves (`movesOn`, and, on the headers, a circuit open or
 * not known closed; the headers' dashes end at the last circuit the water enters), each circuit by its own state
 * (R4) and, where it feeds both kinds, each branch on its own; and the mixing valves of the
 * circuits in `warn` in the warning's colour (I28.5: closed for safety, or not closing). */
export function drawSchematic(
  installation: Installation,
  now: BoilerNow,
  warn: Set<string> = new Set(),
): {
  paths: Paths;
  circuits: CircuitDraw[];
  hotWater: HotWater;
} {
  const p = emptyPaths();
  // A pipe in its heated colour or the still one, and the dashes where water moves along it.
  const add = (d: string, kind: "gray" | "blue" | "red" | "mix", flowing: boolean) => {
    p[kind] += d;
    if (flowing) p.flow += d;
  };
  const hotWater = hotWaterOf(installation.boiler);
  const tank = hotWater === "tank";
  // The tank's loop exists only where there is a tank: a combi's hot water is the house's own.
  const tankHeated = tank && now.tankHeated;
  const tankMoving = tank && now.tankMoving;
  const warmed = now.heatingHeated || tankHeated;
  const moved = now.heatingMoving || tankMoving;
  const { from, share: width } = circuitsArea(installation);
  const alone = installation.circuits.length === 1;
  const circuits: CircuitDraw[] = installation.circuits.map((circuit, k) => {
    const kind = circuitKind(circuit);
    const emitters = emittersOf(circuit);
    const cx = from + width * (k + 0.5);
    const branches = emitters.length > 1 ? branchesOf(kind, cx, width) : undefined;
    const state = now.circuits.find((c) => c.id === circuit.id)?.state ?? "none";
    return {
      id: circuit.id,
      name: circuit.name,
      kind,
      pump: ownPump(kind, emitters, alone),
      emitters,
      ...(branches ? { branches } : {}),
      state,
      active: state === "heat",
      cx,
      left: leftOf(kind, emitters, cx, width, alone, branches),
      setting: circuit.fixed_temperature,
      need: circuit.needed,
    };
  });
  const lastSupply = circuits.length ? circuits[circuits.length - 1].cx - 25 : 300;
  const lastReturn = circuits.length ? returnOf(circuits[circuits.length - 1]) : 300;
  // W45, M1: the dashes on the headers run only as far as the last circuit the water moves into
  // (a circuit `moving`); with none moving, to the installation's last circuit as before.
  const lastMoving = circuits.filter((c) => now.circuits.some((x) => x.id === c.id && x.moving)).pop();
  const flowSupply = lastMoving ? lastMoving.cx - 25 : lastSupply;
  const flowReturn = lastMoving ? returnOf(lastMoving) : lastReturn;

  p.body += "M60 124a14 14 0 0 1 14-14h122a14 14 0 0 1 14 14v222a14 14 0 0 1-14 14h-122a14 14 0 0 1-14-14Z";
  // The headers are heated while the burner heats that water, and move while the water goes that
  // way (`movesOn`) — the colours say what is heated, the dashes what moves, and the dashes end at
  // the last circuit the water enters while the colours run the whole header.
  add(`M210 ${SUPPLY_Y}H300`, warmed ? "red" : "gray", moved);
  p[now.heatingHeated ? "red" : "gray"] += `M300 ${SUPPLY_Y}H${lastSupply}`;
  if (now.heatingMoving) p.flow += `M300 ${SUPPLY_Y}H${flowSupply}`;
  p[now.heatingHeated ? "blue" : "gray"] += `M${lastReturn} ${RETURN_Y}H300`;
  if (now.heatingMoving) p.flow += `M${flowReturn} ${RETURN_Y}H300`;
  add(`M300 ${RETURN_Y}H135V360`, warmed ? "blue" : "gray", moved);
  // The boiler's pump over its supply: green while the pump signal says it runs (as in 0.2.5,
  // whichever way the valve sends the water) or, with no signal picked, while the burner burns
  // for either side (`now.pumpAtWork`, W45 M3) — apart from where the heating water is drawn
  // moving: with every circuit closed the pump's green mark alone says it runs. That holds for a
  // combi heating hot water too: it has no tank loop, but its tap is drawn moving and its pump
  // runs through it. Its mark points the way the water goes.
  p.pumps += circle(BOILER_PUMP_X, SUPPLY_Y, 13);
  p[now.pumpAtWork ? "pumpOn" : "pumpOff"] +=
    `M${BOILER_PUMP_X - 6} ${SUPPLY_Y - 7}L${BOILER_PUMP_X + 8} ${SUPPLY_Y}L${BOILER_PUMP_X - 6} ${SUPPLY_Y + 7}Z`;

  if (tank) {
    p.body += "M255 205a45 10 0 0 1 90 0V410a45 10 0 0 1-90 0Z";
    add(`M300 ${SUPPLY_Y + 11}V228`, tankHeated ? "red" : "gray", tankMoving);
    const coil = "M300 228H272V243H328V258H272V273H328V288H272V303H328V318H272V333H328V348H300V412";
    p[tankHeated ? "coilOn" : "coilOff"] += coil;
    if (tankMoving) p.flow += coil;
    add(`M300 412V${RETURN_Y}`, tankHeated ? "blue" : "gray", tankMoving);
    // The house's water: hot leaves at the top and ends in an arrow out; cold comes in from the
    // same side, its arrow pointing to the tank, and joins the wall near the bottom.
    p.tapHot += `M${TANK_WALL} ${HOT_Y}H${TAP_END - 12}`;
    p.arrRed += `M${TAP_END - 14} ${HOT_Y - 7}L${TAP_END} ${HOT_Y}L${TAP_END - 14} ${HOT_Y + 7}Z`;
    p.tapCold += `M${TAP_END} ${COLD_Y}H${TANK_WALL}`;
    p.arrBlue += `M${TAP_END - 8} ${COLD_Y - 7}L${TAP_END - 22} ${COLD_Y}L${TAP_END - 8} ${COLD_Y + 7}Z`;
    // The three-way valve's ports are green on the side the water moves through only.
    p[moved ? "valveOn" : "valveOff"] += valvePort(300, SUPPLY_Y, "left");
    p[now.heatingMoving ? "valveOn" : "valveOff"] += valvePort(300, SUPPLY_Y, "right");
    p[tankMoving ? "valveOn" : "valveOff"] += valvePort(300, SUPPLY_Y, "bottom");
  } else if (hotWater === "instant") {
    // The house's water through the combi's plate exchanger moves while hot water is drawn: the
    // tap's water, not the pump's.
    const tap = now.hotWater === "on";
    add("M60 300H30", "red", tap);
    p.arrRed += "M32 292L18 300L32 308Z";
    add("M16 330H50", "blue", tap);
    p.arrBlue += "M48 322L62 330L48 338Z";
  }

  for (const c of circuits) {
    const sx = c.cx - 25;
    const rx = returnOf(c);
    const bx = bypassOf(c.cx, width);
    // R4: the circuit's water drawn heated only in "heat", moving only where the water moves on the
    // heating side and a room device is open; its own pump and mixer's valve at work
    // only while its water moves. Where it feeds both kinds, each branch on its own: only an open
    // one is heated or moving, one not known stays still.
    const water = now.circuits.find((x) => x.id === c.id);
    const on = c.active;
    const moving = water?.moving ?? false;
    const radiatorOpen = water?.branches.radiator === "open";
    const floorOpen = water?.branches.floor === "open";
    const mixing = c.kind !== "direct";
    // A circuit feeding both splits at a tee below its pump's place, its pump (behind a mixer) and
    // its valve higher than on the others, which feed their emitter at y 290.
    const fed = c.branches ? TEE_Y : 290;
    const pumpY = c.branches ? BRANCH_PUMP_Y : PUMP_Y;
    const valveY = c.branches ? BRANCH_VALVE_Y : VALVE_Y;
    if (mixing) {
      add(`M${sx} ${SUPPLY_Y}V${valveY - 11}`, on ? "red" : "gray", moving);
      add(`M${sx} ${valveY + 11}V${fed}`, on ? "mix" : "gray", moving);
      const warned = warn.has(c.id);
      for (const port of ["top", "bottom", "left"] as const) {
        if (warned) p.valveWarn = (p.valveWarn ?? "") + valvePort(sx, valveY, port);
        else p[moving ? "valveOn" : "valveOff"] += valvePort(sx, valveY, port);
      }
      add(`M${rx} 432H${bx}V${valveY}H${sx - 11}`, on ? "blue" : "gray", moving);
    } else {
      add(`M${sx} ${SUPPLY_Y}V${fed}`, on ? "red" : "gray", moving);
    }
    if (c.pump) {
      p.pumps += circle(sx, pumpY, 13);
      p[moving ? "pumpOn" : "pumpOff"] += `M${sx - 7} ${pumpY - 6}L${sx + 7} ${pumpY - 6}L${sx} ${pumpY + 8}Z`;
    }
    const supply = on ? (mixing ? "mix" : "red") : "gray";
    const back = on ? "blue" : "gray";
    if (c.branches) {
      // Each branch's outer pipe, the radiator's right end and the floor's left side.
      const [radLeft, radRight] = c.branches.radiator;
      const [floorLeft, floorRight] = c.branches.floor;
      const outerLeft = radLeft + 3.5;
      const outerRight = floorRight - 3.5;
      const radEnd = radRight - 3.5;
      // The tee, then a branch each way from it: to the radiator's top, to the floor's.
      // W9: a branch open only for a valve held for the pump moves, and takes no heat.
      const radHeated = on && radiatorOpen && !water?.heldOpen?.radiator;
      const floorHeated = on && floorOpen && !water?.heldOpen?.floor;
      const radMoving = moving && radiatorOpen;
      const floorMoving = moving && floorOpen;
      p[supply] += circle(sx, TEE_Y, 3);
      add(`M${sx} ${TEE_Y}H${outerLeft}V${BRANCH_TOP}H${radEnd}`, radHeated ? supply : "gray", radMoving);
      add(`M${sx} ${TEE_Y}H${outerRight}V${BRANCH_TOP}`, floorHeated ? supply : "gray", floorMoving);
      const radWidth = radRight - radLeft;
      drawRadiator(p, (radLeft + radRight) / 2, radWidth / 2 - 0.5, radHeated, radMoving, {
        top: BRANCH_TOP + 6,
        bottom: BRANCH_BOTTOM - 6,
        bar: Math.round(Math.min(10, radWidth / 5) * 10) / 10,
        on: "branchRadOn",
        off: "branchRadOff",
      });
      drawBranchFloor(p, floorLeft + 3, outerRight, floorHeated, floorMoving);
      // Each branch's return down its outer side, to where the two join the circuit's return.
      add(`M${radEnd} ${BRANCH_BOTTOM}H${outerLeft}V${COLLECTOR_Y}H${rx}`, radHeated ? back : "gray", radMoving);
      add(`M${outerRight} ${BRANCH_BOTTOM}V${COLLECTOR_Y}H${rx}`, floorHeated ? back : "gray", floorMoving);
      if (rx < outerRight - 6) p[back] += circle(rx, COLLECTOR_Y, 3);
    } else if (c.emitters[0] === "radiator") {
      // Its supply header ends 4 short of its right side, its return header starts 3 in from its left.
      const { x, half } = emitterOf("radiator", c.kind, c.cx, width);
      add(`M${sx} 290H${x + half - 4}`, supply, moving);
      drawRadiator(p, x, half, on, moving);
      add(`M${x - half + 3} 390H${rx}`, back, moving);
    } else {
      const { x, half } = emitterOf("floor", c.kind, c.cx, width);
      drawFloor(p, x, half, sx, rx, on, moving);
    }
    add(`M${rx} ${c.branches ? COLLECTOR_Y : 390}V${RETURN_Y}`, back, moving);
  }
  return { paths: p, circuits, hotWater };
}

/** How a circuit is fed, in words, as the drawing names it under the circuit: a thermostatic
 * valve with its setting, another automation with what it needs, else what it is. */
export function circuitFed(
  c: Pick<CircuitDraw, "kind" | "setting" | "need" | "mixing" | "second">,
  language: string,
  t: (key: string, values?: Record<string, string>) => string,
): string {
  // I28.5: a mixing valve the plugin runs — its target, then what its drive does now.
  if (c.kind === "plugin_valve") return c.mixing ? [c.mixing.fed, ...c.mixing.parts].join(" · ") : t("schematic.plugin_valve");
  // W32: a circuit the boiler mixes itself — its water, and what it does now.
  if (c.kind === "boiler_mixed" && c.second) return c.second.fed;
  return c.kind === "fixed_valve" && c.setting != null
    ? t("schematic.fixed_valve", { value: formatTemperature(c.setting, language, 0) })
    : c.kind === "other" && c.need != null
      ? t("schematic.other_need", { value: formatTemperature(c.need, language, 0) })
      : t(`schematic.${c.kind}`);
}

/** The whole schematic now: the drawing, and its labels — the boiler's state, the measured
 * temperatures where their entities are picked, each circuit's name and how it is fed. What the
 * boiler does and which circuits take heat is `boilerNow`'s reading (R1–R4): a circuit takes heat
 * only while the burner burns for heating and a room device in it is open as the plugin counts
 * them ("Calling for heat", recorded, so the last 24 h show them too; `inputs.past`: the states
 * are a past moment's). */
export function schematicView(inputs: LiveInputs): Schematic {
  const { installation, states, language, t } = inputs;
  const boiler = boilerNow(inputs, inputs.past !== true);
  // I28.5: each mixing valve the plugin runs, with what its drive does as Control state says it.
  // A valve closed for safety lets no water into its circuit — unless it does not close, or its
  // controller takes no value low enough (`boilerNow` says which); each is drawn in the warning's
  // colour.
  const drives = mixingNow(states[installation.entities.control_state ?? ""]);
  const second = secondCircuitNow(states[installation.entities.control_state ?? ""]); // W32
  // W32 (R8): whose water the boiler gives now; not known for a past moment.
  const source = inputs.past === true ? null : waterSource(states[installation.entities.control_state ?? ""]);
  const mixing = new Map<string, MixingView>();
  const warn = new Set<string>();
  for (const circuit of installation.circuits) {
    if (!isMixing(circuit)) continue;
    const now = mixingFor(drives, circuit.id);
    const detail = mixingDetail(mixingSettings(circuit), now, language, t);
    mixing.set(circuit.id, { ...detail, mixed: now?.mixed ?? null, live: now != null });
    const safety = now != null && (now.state === "safety" || now.safety != null);
    if (safety || now?.notClosing) warn.add(circuit.id);
  }
  const drawn = drawSchematic(installation, boiler, warn);
  const { paths, hotWater } = drawn;
  // A circuit without a name of its own is named by its number in the settings ("1"): shown as
  // "Circuit 1", how it is fed under it (U2, the owner, 2026-12-07: "Circuit: 1").
  const circuits = drawn.circuits.map((c) => {
    const named = { ...c, name: circuitName(c.name, t) };
    const view = mixing.get(c.id);
    const said = second && second.circuit === c.id && c.kind === "boiler_mixed" ? secondDetail(second, language, t) : null;
    // I30: its own supply and return in words, for the narrow card's list.
    const info = installation.circuits.find((circuit) => circuit.id === c.id);
    const now = info ? circuitWaterNow(info, source) : null;
    const marked = now ? { ...named, waterNow: { basis: now.basis, ...waterNowWords(now, t) } } : named;
    const withMixing: CircuitDraw = view ? { ...marked, mixing: view } : said ? { ...marked, second: said } : marked;
    const water =
      info && ownWater(info)
        ? [
            info.supply_sensor && !view?.live
              ? t("schematic.circuit_supply", { value: formatTemperature(waterReading(states, info.supply_sensor), language) })
              : null,
            info.return_sensor
              ? t("schematic.circuit_return", { value: formatTemperature(waterReading(states, info.return_sensor), language) })
              : null,
          ].filter((part): part is string => part != null)
        : [];
    return water.length ? { ...withMixing, water: water.join(" · ") } : withMixing;
  });
  const box = viewBoxOf(installation);
  const { from, share, count } = circuitsArea(installation);
  const signal = (name: string) => states[installation.signals[name] ?? ""];
  const flame = boiler.flame === "on";
  const labels: Label[] = [{ kind: "inside", x: 135, y: 132, text: t("schematic.boiler"), minor: true }];
  labels.push({ kind: "inside", x: 135, y: 262, text: t(boilerWords(boiler)), wrap: true });
  const modulation = numberOf(signal("modulation")?.state);
  if (flame && modulation != null) {
    labels.push({
      kind: "inside", x: 135, y: 298, minor: true,
      text: t("tiles.flame_modulation", { value: formatNumber(modulation, language, 0) }),
    });
  }
  const flow = signal("flow");
  // The water leaving the boiler, over its pump: standing 4 above the pump's top, its stroke
  // included, so a badge that grows in a narrow card grows up, never onto the pump (I15).
  if (flow) {
    labels.push({
      kind: "value", x: BOILER_PUMP_X, y: SUPPLY_Y - 13 - 0.75 - 4, above: true,
      text: formatTemperature(entityCelsius(flow), language),
    });
  }
  const ret = signal("return");
  if (ret) labels.push({ kind: "value", x: 220, y: 492, text: formatTemperature(entityCelsius(ret), language) });
  const pressure = signal("pressure");
  if (pressure) {
    const bar = numberOf(pressure.state);
    labels.push({ kind: "value", x: 88, y: 390, text: bar == null ? "—" : `${formatNumber(bar, language, 1)} bar` });
  }
  const outdoor = entityCelsius(signal("outdoor"));
  if (outdoor != null) {
    // Top right, over the last circuit: 75 in from the box's right.
    const x = box.x + box.width - 75;
    labels.push({ kind: "value", x, y: 108, text: formatTemperature(outdoor, language), caption: t("tiles.outdoor") });
  }
  if (hotWater === "tank") {
    labels.push({ kind: "text", x: 376, y: 444, text: t("schematic.tank") });
    // Each under or over its own pipe, right of the tank, away from the heating's pipes, wrapping
    // short of the first circuit (I14).
    const x = TANK_WALL + 5;
    const first = Math.min(from + share * count, ...circuits.map((c) => c.left));
    const room = Math.max(60, first - 8 - x);
    labels.push({ kind: "text", x, y: HOT_Y + 7, text: t("schematic.tank_hot_water"), pipe: "below", room });
    labels.push({ kind: "text", x, y: COLD_Y - 7, text: t("schematic.tank_cold_water"), pipe: "above", room });
  } else if (hotWater === "instant") {
    // Left of the boiler, where a narrow card has no room for them: the arrows stay.
    labels.push({ kind: "text", x: 56, y: 282, text: t("schematic.hot_water"), end: true, minor: true });
    labels.push({ kind: "text", x: 56, y: 348, text: t("schematic.cold_water"), end: true, minor: true });
  }
  // Each circuit's share of the width: its name and how it is fed wrap to it, smaller with four or
  // five circuits (the owner, 2026-11-30: with four or five they ran into each other).
  const crowded = circuits.length >= 4;
  for (const c of circuits) {
    // I29.5: under a mixing valve the plugin runs, beside which its mixed water stands, the
    // shorter words, so its state is never cut; with four or five circuits, all of them.
    const fed =
      c.mixing?.live && !crowded ? [c.mixing.fed, ...c.mixing.brief].join(" · ") : circuitFed(c, language, t);
    // Below the return pipe, where nothing is drawn: under the circuit, clear of its pipes.
    labels.push({
      kind: "text", x: c.cx, y: NAMES_Y, text: c.name, detail: fed, room: share - NAMES_GAP, minor: true,
      ...(crowded ? { small: true } : {}),
      ...(c.mixing?.live && !crowded ? { full: [c.mixing.fed, ...c.mixing.parts].join(" · ") } : {}),
      ...(c.waterNow ? { waterNow: c.waterNow } : {}),
      ...(c.state === "held_open" ? { heldOpen: t(circuitWords(c.state)) } : {}),
    });
    if (c.mixing?.live && !crowded) {
      // I28.5: the mixed water at its valve, right of it, between the supply pipe and the
      // circuit's pump: "—" where its sensor gives nothing. With four or five circuits there is
      // no room beside the valve: the name's block under the circuit says it.
      const valveY = c.branches ? BRANCH_VALVE_Y : VALVE_Y;
      labels.push({
        kind: "value", x: c.cx - 25 + 17, y: valveY, start: true, minor: true,
        text: formatTemperature(c.mixing.mixed, language),
      });
    }
    // I30: a circuit with water of its own — its supply at its valve, where the plugin does not
    // run it (that one's mixed water is above), and its return left of its return pipe, between
    // a mixer's bypass and the main return, inside its own share (right of it, the last circuit's
    // ran past a widget's card): "—" where its sensor gives nothing. Not with four or five
    // circuits: no room.
    const info = installation.circuits.find((circuit) => circuit.id === c.id);
    if (info && ownWater(info) && !crowded) {
      if (info.supply_sensor && !c.mixing?.live) {
        const valveY = c.branches ? BRANCH_VALVE_Y : VALVE_Y;
        labels.push({
          kind: "value", x: c.cx - 25 + 17, y: valveY, start: true, minor: true,
          text: formatTemperature(waterReading(states, info.supply_sensor), language),
        });
      }
      if (info.return_sensor) {
        labels.push({
          kind: "value", x: returnOf(c) - 6, y: CIRCUIT_RETURN_Y, end: true, minor: true,
          text: formatTemperature(waterReading(states, info.return_sensor), language),
        });
      }
    }
    if (c.branches) {
      // Each emitter's name under it, above the returns, held in from the branches' outer pipes:
      // the radiator's from its left, the floor's to its right — one row while the share of the
      // width holds both, else one row each.
      const rows = circuits.length > 2;
      const named = { kind: "text", minor: true, small: true } as const;
      labels.push({
        ...named, x: c.branches.radiator[0] + BRANCH_INSET, y: rows ? 382 : 391, start: true,
        text: t("schematic.emitter_radiator"),
      });
      labels.push({
        ...named, x: c.branches.floor[1] - BRANCH_INSET, y: rows ? 400 : 391, end: true,
        text: t("schematic.emitter_floor"),
      });
    }
  }
  const warnings = circuits.flatMap((c) => {
    const text = c.mixing?.warning ?? c.second?.warning;
    return text ? [{ id: c.id, name: c.name, text }] : [];
  });
  return { paths, circuits, hotWater, now: boiler, labels, flame, box, warnings };
}
