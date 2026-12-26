// The curve card's arithmetic (docs/en/development/plans/plan-i10-boiler-page.md, I10.3c): where things
// fall on the chart, "where we are" from the control state, and the last days' decisions from the
// recorder — with control off (I15.2), where the curve stands now beside the boiler's own water, and
// the boiler's own setpoints of the last days. The curve's points themselves come from the plugin
// (vtherm_smart_boiler/curve): the
// page never computes a curve of its own — only where a draft's handle sits at the design point.
import { numberOf } from "./format";
import {
  colourOf,
  isMixing,
  mixingFor,
  mixingNow,
  mixingSettings,
  ownWaterSettings,
  waterChoice,
  type MixingSettings,
  type WaterOf,
} from "./mixing";
import { sampleAt, type History, type Sample } from "./timeline";
import type { CircuitInfo, CurveSettings, HassEntity, Installation, PageBound } from "./types";
import { MAIN_GROUP, circuitGroup, floorGroup } from "./water-source";
import {
  attributeCelsius,
  celsiusOf,
  differenceToShown,
  entityCelsius,
  fromShown,
  temperatureUnit,
  toShown,
} from "./units";

export type Point = [outdoor: number, water: number];

export interface Chart {
  outdoorFrom: number;
  outdoorTo: number;
  waterFrom: number;
  waterTo: number;
}

/** The water's real bounds (I14.16, N24): the lowest water temperature, and the highest the
 * installation lets through — the lowest of control's own cap, the circuit's maximum (the
 * plugin sends 70 °C where the circuit gives none) and the boiler's own, as control applies
 * them. The lowest is `null` where none is entered (the owner's decision of 2026-11-30). */
export function waterBounds(settings: CurveSettings): { lowest: number | null; highest: number } {
  const caps = [settings.hard_max, settings.circuit_max, settings.boiler_max].filter(
    (v): v is number => typeof v === "number" && Number.isFinite(v),
  );
  const highest = Math.min(...caps);
  const lowest = typeof settings.hard_min === "number" ? Math.min(settings.hard_min, highest) : null;
  return { lowest, highest };
}

/** The chart's ranges: down past the design point's frost, up to 20 °C outdoors — the plugin's
 * points end there, and a mark beyond widens only the drawn axis (`chartAcross`); the water from
 * just below the lowest to just past the highest — or the design point, where it lies above. */
export function chartFor(settings: CurveSettings): Chart {
  const { lowest, highest } = waterBounds(settings);
  // Without a lowest, from just below the room reference, where the curve starts.
  const floor = lowest ?? settings.room;
  return {
    outdoorFrom: Math.min(-20, Math.floor(settings.design_outdoor / 5) * 5 - 5),
    outdoorTo: 20,
    waterFrom: Math.max(0, Math.floor(floor / 5) * 5 - 5),
    waterTo: Math.ceil(Math.max(highest, settings.design_flow) / 5) * 5 + 5,
  };
}

/** A point's place as shares of the chart (0–1, left to right and top to bottom): the usual
 * axes — colder on the left, warmer on the right, the water upwards — so the heating curve falls
 * to the right (the owner's choice of 2026-12-15, W30; it replaces I10's "as boiler manuals draw
 * it", which no source supports: manuals draw it both ways). */
export function place(chart: Chart, outdoor: number, water: number): { x: number; y: number } {
  return {
    x: (outdoor - chart.outdoorFrom) / (chart.outdoorTo - chart.outdoorFrom),
    y: (chart.waterTo - water) / (chart.waterTo - chart.waterFrom),
  };
}

/** An SVG path through `points` in a `width` × `height` box. */
export function pathOf(chart: Chart, points: Point[], width: number, height: number): string {
  return points
    .map(([o, w], i) => {
      const { x, y } = place(chart, o, w);
      return `${i ? "L" : "M"}${(x * width).toFixed(1)} ${(y * height).toFixed(1)}`;
    })
    .join("");
}

/** The ticks every `step` within `from`–`to`. */
export function ticks(from: number, to: number, step: number): number[] {
  const out: number[] = [];
  for (let v = Math.ceil(from / step) * step; v <= to + 1e-9; v += step) out.push(Math.round(v * 10) / 10);
  return out;
}

/** I14.13: an axis' ticks within `from`–`to` (°C), on round numbers of the unit shown — every
 * `step` in °C, every two steps in °F — each with its place in °C and its label. */
export function axisTicks(from: number, to: number, step: number): { at: number; label: number }[] {
  if (temperatureUnit() === "°C") return ticks(from, to, step).map((v) => ({ at: v, label: v + 0 }));
  return ticks(toShown(from), toShown(to), step * 2).map((v) => ({ at: fromShown(v), label: v + 0 })); // + 0: never "−0"
}

function num(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export interface Where {
  outdoor: number;
  water: number;
}

/** "Where we are": the outdoor temperature the water was decided with and the water decided,
 * from the control state; nothing before a decision. */
export function whereNow(controlState: HassEntity | undefined): Where | null {
  const a = controlState?.attributes ?? {};
  // I14.13: the plugin's attributes are in Home Assistant's unit.
  const outdoor = num(a.curve_outdoor) == null ? null : attributeCelsius(a.curve_outdoor);
  const water = num(a.target) == null ? null : attributeCelsius(a.target);
  if (outdoor == null || water == null) return null;
  return { outdoor, water };
}

/** I15.2: the outdoor temperature the curve would use now, from the control state — control on
 * or off; `null` where the plugin does not say (an older plugin, or no reading yet). */
export function curveOutdoorNow(controlState: HassEntity | undefined): number | null {
  const value = controlState?.attributes.curve_outdoor_now;
  return num(value) == null ? null : attributeCelsius(value);
}

/** I15.2: the boiler's own water now — the heating setpoint the boiler reports (its signal), else
 * the setpoint control reads back from it; `null` where neither is known. */
export function boilerWaterNow(chSetpoint: HassEntity | undefined, controlSetpoint: HassEntity | undefined): number | null {
  return entityCelsius(chSetpoint) ?? attributeCelsius(controlSetpoint?.attributes.read_back);
}

/** I15.2: where the curve stands while control does not set the water — switched off, or on but
 * not deciding: at the outdoor temperature it would use now, the curve's water there (`null`
 * outside the curve's points), and the boiler's own water now. `null` where neither the curve's
 * water nor the boiler's is known. */
export interface CurveOff {
  outdoor: number | null;
  water: number | null;
  boiler: number | null;
}

export function curveOff(outdoor: number | null, points: Point[] | null, boiler: number | null): CurveOff | null {
  const water = outdoor == null || !points ? null : waterAt(points, outdoor);
  if (water == null && boiler == null) return null;
  return { outdoor, water, boiler };
}

/** I15.2: the entities the last days' dots are read from, in the recorder: the control state and
 * its confirmed setpoint (under control), and the boiler's own heating setpoint, the outdoor
 * temperature — the sensor, else the weather — and what tells the boiler heated the rooms (with
 * control off). */
export interface PastSources {
  control?: string;
  setpoint?: string;
  boilerSetpoint?: string;
  outdoor?: string;
  weather?: string;
  flame?: string;
  hotWater?: string;
  heating?: string;
}

export function pastSources(installation: Installation): PastSources {
  const { entities, signals } = installation;
  return {
    control: entities.control_state,
    setpoint: entities.control_setpoint,
    boilerSetpoint: signals.ch_setpoint,
    outdoor: signals.outdoor,
    weather: installation.weather ?? undefined,
    flame: signals.flame,
    hotWater: signals.dhw_active,
    heating: signals.ch_active,
  };
}

/** The entities to ask the recorder for, each once. */
export function pastEntities(sources: PastSources): string[] {
  return [...new Set(Object.values(sources).filter((id): id is string => Boolean(id)))];
}

/** An entity's temperature at `t` in °C, read in its own unit; `null` where unknown then. */
function temperatureAt(samples: Sample[] | undefined, t: number): number | null {
  const sample = sampleAt(samples, t);
  return sample ? celsiusOf(numberOf(sample.state), sample.attributes.unit_of_measurement) : null;
}

/** The outdoor temperature at `t`: the sensor's, else the weather's, in °C. */
function outdoorAt(history: History, sources: PastSources, t: number): number | null {
  const sensor = sources.outdoor ? temperatureAt(history[sources.outdoor], t) : null;
  if (sensor != null) return sensor;
  const weather = sources.weather ? sampleAt(history[sources.weather], t) : undefined;
  return weather ? attributeCelsius(weather.attributes.temperature, weather.attributes.temperature_unit) : null;
}

/** One point an hour at most, at the first moment of each hour that gives one. */
function hourly(times: number[], pointAt: (t: number) => Point | null): Point[] {
  const out: Point[] = [];
  let lastHour = Number.NEGATIVE_INFINITY;
  for (const t of [...new Set(times)].sort((a, b) => a - b)) {
    const hour = Math.floor(t / 3600000);
    if (hour === lastHour) continue;
    const point = pointAt(t);
    if (!point) continue;
    lastHour = hour;
    out.push(point);
  }
  return out;
}

/** Under control: its decisions of the last days while heating, at most one an hour — the dots
 * beside the curve, where the water really went: the outdoor temperature the water was decided
 * with, and the setpoint the boiler confirmed then; else the heating setpoint it reported, else
 * the decided water. The recorder keeps the first two — not the decided water, which changes too
 * often to be kept (I15.2: before, the dots read only that, and Home Assistant showed none). */
export function pastDecisions(history: History, sources: PastSources): Point[] {
  const states = sources.control ? (history[sources.control] ?? []) : [];
  return hourly(
    states.filter((s) => s.state === "heating").map((s) => s.t),
    (t) => {
      const attributes = sampleAt(states, t)?.attributes ?? {};
      const outdoor = num(attributes.curve_outdoor) == null ? null : attributeCelsius(attributes.curve_outdoor);
      const water =
        (sources.setpoint ? temperatureAt(history[sources.setpoint], t) : null) ??
        (sources.boilerSetpoint ? temperatureAt(history[sources.boilerSetpoint], t) : null) ??
        (num(attributes.target) == null ? null : attributeCelsius(attributes.target));
      return outdoor == null || water == null ? null : [outdoor, water];
    },
  );
}

/** Control's states in which it leaves the boiler's water to the boiler: switched off, not
 * allowed, handed back. */
const BOILER_OWN = new Set(["disabled", "not_allowed", "handed_back"]);

/** I15.2, with control off: the boiler's own heating setpoint against the outdoor temperature in
 * the last days, at most one an hour, only while the boiler heated the rooms and control left the
 * water to it — a check of the curve against what the boiler does. The boiler heats the rooms
 * while its central heating is active, where that is picked; else while its flame burns and it
 * makes no hot water. None without the boiler's setpoint, or without either to tell it heated. */
export function pastBoiler(history: History, sources: PastSources): Point[] {
  const { boilerSetpoint, heating, flame, hotWater, control } = sources;
  if (!boilerSetpoint || !(heating || flame)) return [];
  const on = (id: string | undefined, t: number) => (id ? sampleAt(history[id], t)?.state === "on" : false);
  const heats = (t: number) => (heating ? on(heating, t) : on(flame, t) && !on(hotWater, t));
  const own = (t: number) => {
    const state = control ? sampleAt(history[control], t)?.state : undefined;
    return state != null && BOILER_OWN.has(state);
  };
  const times = pastEntities(sources).flatMap((id) => (history[id] ?? []).map((s) => s.t));
  return hourly(times, (t) => {
    if (!heats(t) || !own(t)) return null;
    const water = temperatureAt(history[boilerSetpoint], t);
    const outdoor = outdoorAt(history, sources, t);
    return water == null || outdoor == null ? null : [outdoor, water];
  });
}

/** A draft of what the page changes: the curve's slope and shift (I14.11), and where the page
 * offers them, control's ramp and decision interval (I14.12). */
export interface Draft {
  slope: number;
  shift: number;
  ramp_k_per_min?: number;
  decision_interval_min?: number;
}

/** The settings' own bounds and steps (the plugin's `core/curve.py`, the curve's form). */
export const SLOPE = { min: 0.2, max: 4, step: 0.05 };
export const SHIFT = { min: -15, max: 15, step: 0.5 };

/** What the page may change, in the page's order: the curve's two, then control's pace. */
export const PARAMETERS = ["slope", "shift", "ramp_k_per_min", "decision_interval_min"] as const;
export type Parameter = (typeof PARAMETERS)[number];
/** The parameters that change the curve itself — the others do not move it. */
export const CURVE_PARAMETERS: readonly Parameter[] = ["slope", "shift"];

const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));

/** The parameters the plugin lets the page change now, in the page's order: what its view
 * names; an older plugin, which names none, the curve's two. */
export function pageParameters(settings: CurveSettings): Parameter[] {
  const page = settings.page;
  return page ? PARAMETERS.filter((key) => key in page) : [...CURVE_PARAMETERS];
}

/** A parameter's bounds, step and unit as the settings give them — in Home Assistant's unit
 * (I14.13); the curve's own where an older plugin sends none. */
export function boundOf(settings: CurveSettings, key: Parameter): PageBound {
  const sent = settings.page?.[key];
  if (sent) return sent;
  if (key === "slope") return { ...SLOPE, unit: null };
  const fahrenheit = temperatureUnit() === "°F";
  return {
    min: differenceToShown(SHIFT.min),
    max: differenceToShown(SHIFT.max),
    step: fahrenheit ? 1 : SHIFT.step,
    unit: temperatureUnit(),
  };
}

/** I14.13: what a value the page keeps — the plugin's own: K, K per minute — is multiplied by
 * to be shown in its bound's unit. The page changes no temperature, only differences: the shift
 * and the ramp (°F: by nine fifths); the slope and the interval as they are. */
function factor(bound: PageBound): number {
  return bound.unit?.startsWith("°F") ? 9 / 5 : 1;
}

/** A value the page keeps as its bound shows it. */
export function toBound(value: number, bound: PageBound): number {
  return value * factor(bound);
}

/** A value its bound shows as the page keeps it. */
export function fromBound(value: number, bound: PageBound): number {
  return value / factor(bound);
}

/** What a draft changes, as the settings' form takes it: in its bounds' units, on their steps
 * (I14.13: the plugin converts them back, as its form does). */
export function savedChanges(settings: CurveSettings, draft: Draft): Partial<Record<Parameter, number>> {
  const out: Partial<Record<Parameter, number>> = {};
  for (const [key, value] of Object.entries(draftChanges(settings, draft)) as [Parameter, number][]) {
    const bound = boundOf(settings, key);
    out[key] = stepped(toBound(value, bound), bound);
  }
  return out;
}

/** A value on its parameter's step, within its bounds. */
export function stepped(value: number, bound: PageBound): number {
  const decimals = Math.max(0, -Math.floor(Math.log10(bound.step)) + 1);
  const onStep = Math.round((value - bound.min) / bound.step) * bound.step + bound.min;
  return clamp(Number(onStep.toFixed(decimals)), bound.min, bound.max);
}

/** The value the settings hold for a parameter; `null` for one they hold none of. */
export function savedValue(settings: CurveSettings, key: Parameter): number | null {
  const value = settings[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

/** A draft from the settings, each parameter the page offers at its saved value. */
export function draftOf(settings: CurveSettings): Draft {
  const draft: Draft = { slope: settings.slope, shift: settings.shift };
  for (const key of pageParameters(settings)) {
    const value = savedValue(settings, key);
    if (value != null) draft[key] = value;
  }
  return draft;
}

/** What a draft changes, parameter by parameter. The curve always has a slope: the default
 * until an administrator changes it (I14.12). */
export function draftChanges(settings: CurveSettings, draft: Draft): Partial<Record<Parameter, number>> {
  const out: Partial<Record<Parameter, number>> = {};
  for (const key of pageParameters(settings)) {
    const value = draft[key];
    if (value == null) continue;
    if (value !== savedValue(settings, key)) out[key] = value;
  }
  return out;
}

/** A slope on the form's steps, within its bounds. */
export function steppedSlope(slope: number): number {
  return clamp(Number((Math.round(slope / SLOPE.step) * SLOPE.step).toFixed(2)), SLOPE.min, SLOPE.max);
}

/** The water a draft gives at the design point: where the handle sits. */
export function designWater(settings: CurveSettings, draft: Draft): number {
  return settings.room + draft.slope * (settings.room - settings.design_outdoor) + draft.shift;
}

/** The handle dragged up or down at the design point: the slope that puts the curve's water
 * there, on the form's steps and within its bounds; the shift stays. The plugin's checks still
 * judge it. */
export function dragTo(chart: Chart, y: number, settings: CurveSettings, draft: Draft): Pick<Draft, "slope"> {
  const water = chart.waterTo - clamp(y, 0, 1) * (chart.waterTo - chart.waterFrom);
  return { slope: steppedSlope((water - draft.shift - settings.room) / (settings.room - settings.design_outdoor)) };
}

/** The draft's water at one outdoor temperature, read off the points the plugin gave. */
export function waterAt(points: Point[], outdoor: number): number | null {
  for (let i = 1; i < points.length; i++) {
    const [o0, w0] = points[i - 1];
    const [o1, w1] = points[i];
    if (outdoor >= o0 && outdoor <= o1) {
      return o1 === o0 ? w0 : w0 + ((w1 - w0) * (outdoor - o0)) / (o1 - o0);
    }
  }
  return null;
}

// ------------------------------------------------------------- the circuits behind a mixing valve

/** I28.5: a circuit behind a mixing valve the plugin runs, as the curve card draws it: its own
 * line — its water fixed, or on a curve of its own — beside the main curve, in a colour of its
 * own, with its "where we are" at the house's one outdoor temperature (I28.2: every curve reads
 * the same). */
export interface MixingLine {
  id: string;
  /** The circuit's name as the installation gives it (a number for one without a name). */
  name: string;
  control: CircuitInfo["control"];
  /** Its colour, in the order of the mixing circuits (`mixing.ts`, `MIXING_COLOURS`). */
  colour: number;
  settings: MixingSettings;
  /** Its target now, °C, as Control state gives it; `null` where it does not. */
  target: number | null;
  /** W32: a line that is no mixing valve's (`ownWaterLines`), whose `id` is its group's — whose
   * water it is, and its circuit; both missing for a mixing circuit, whose `id` is the
   * circuit's. */
  own?: WaterOf;
  circuit?: string;
}

/** The mixing circuits in the settings' order; none for an installation without one, whose card
 * stays as it was. */
export function mixingLines(installation: Installation, controlState: HassEntity | undefined): MixingLine[] {
  const now = mixingNow(controlState);
  return installation.circuits.filter(isMixing).map((circuit, k) => ({
    id: circuit.id,
    name: circuit.name,
    control: circuit.control,
    colour: colourOf(k),
    settings: mixingSettings(circuit) as MixingSettings,
    target: mixingFor(now, circuit.id)?.target ?? null,
  }));
}

/** W32: every other circuit's water of its own, and that of the floor rooms sharing a straight
 * one, drawn as the mixing circuits' lines and after them — their colours go on from `after`
 * lines. Its highest water is the circuit's, never above the highest the boiler may give; none
 * for a circuit on the main curve, or not answered, or from an older plugin. */
export function ownWaterLines(installation: Installation, after: number): MixingLine[] {
  const highest = installation.curve ? waterBounds(installation.curve).highest : null;
  const lines: MixingLine[] = [];
  for (const circuit of installation.circuits) {
    for (const own of ["water", "floor"] as const) {
      const settings = ownWaterSettings(circuit, own);
      if (!settings) continue;
      const caps = [settings.maximum, highest].filter((v): v is number => v != null && Number.isFinite(v));
      lines.push({
        id: own === "floor" ? floorGroup(circuit.id) : circuitGroup(circuit.id),
        name: circuit.name,
        control: circuit.control,
        colour: colourOf(after + lines.length),
        settings: { ...settings, maximum: caps.length ? Math.min(...caps) : null },
        target: null,
        own,
        circuit: circuit.id,
      });
    }
  }
  return lines;
}

/** W32: the group of a line, as Control state names whose water the boiler gives: a line of
 * `ownWaterLines` is named by it. */
export function lineGroup(line: Pick<MixingLine, "id" | "own">): string {
  return line.own ? line.id : circuitGroup(line.id);
}

/** W32: the groups whose water the main curve gives — its own, and each circuit of another
 * automation, or one the boiler mixes itself, the user put on it: it has a name of its own but no
 * line of its own. */
export function mainCurveGroups(installation: Installation): string[] {
  const others = installation.circuits.filter(
    (circuit) =>
      (circuit.control === "separate" || circuit.control === "through_boiler") &&
      waterChoice(circuit, "water") === "main_curve",
  );
  return [MAIN_GROUP, ...others.map((circuit) => circuitGroup(circuit.id))];
}

/** The lowest water a mixing circuit's curve is asked with (the settings' own lowest, `core/
 * limits.py`): the main curve's lowest water does not hold a mixed circuit's water up. */
export const MIXING_LOWEST = 10;

/** What the plugin's `curve` command is asked for a mixing circuit's own curve — its slope and
 * shift, its maximum as the highest water: the points are the plugin's (`core/curve.py`), never
 * the page's. `null` for a fixed water, or a curve whose slope, shift or maximum is not known. */
export function mixingAsk(settings: MixingSettings): Record<string, number> | null {
  const { mode, slope, shift, maximum } = settings;
  if (mode !== "curve" || slope == null || shift == null || maximum == null || maximum <= MIXING_LOWEST) return null;
  return { slope, shift, hard_min: MIXING_LOWEST, hard_max: maximum };
}

/** A fixed water's line: flat across the chart, never above the circuit's maximum; `null` for a
 * circuit whose water is not fixed, or whose temperature is not known. */
export function fixedLine(chart: Chart, settings: MixingSettings): Point[] | null {
  if (settings.mode !== "fixed" || settings.fixed == null) return null;
  const water = settings.maximum == null ? settings.fixed : Math.min(settings.fixed, settings.maximum);
  return [
    [chart.outdoorFrom, water],
    [chart.outdoorTo, water],
  ];
}

/** A mixing circuit's "where we are": at the house's one outdoor temperature, its target now as
 * Control state gives it, else its line's water there; `null` where neither is known. */
export function mixingWhere(outdoor: number | null, target: number | null, points: Point[] | null): Where | null {
  if (outdoor == null) return null;
  const water = target ?? (points ? waterAt(points, outdoor) : null);
  return water == null ? null : { outdoor, water };
}

/** The chart reaching down to the lowest water a mixing circuit's line or point shows, on the
 * same 5-K steps; the same chart where none lies below it. */
export function chartWith(chart: Chart, waters: number[]): Chart {
  const lowest = Math.min(...waters.filter((w) => Number.isFinite(w)));
  if (!Number.isFinite(lowest) || lowest - 2 >= chart.waterFrom) return chart;
  return { ...chart, waterFrom: Math.max(0, Math.floor(lowest / 5) * 5 - 5) };
}

/** The furthest the drawn outdoor axis reaches (°C), the range of the plugin's curve command. */
export const OUTDOOR_LIMIT = 40;

/** Whether a mark's outdoor temperature (°C) may be drawn: a finite value within
 * −40…+40 °C; a broken sensor's value is left out of the drawing and out of the axis (W30). */
export function drawable(outdoor: number | null | undefined): outdoor is number {
  return typeof outdoor === "number" && Number.isFinite(outdoor) && Math.abs(outdoor) <= OUTDOOR_LIMIT;
}

/** W30: the chart with its outdoor axis widened to the marks drawn (°C), in 5-K steps and never
 * onto the edge: a mark warmer than `outdoorTo` moves it to `floor(warmest / 5) × 5 + 5`, one
 * colder than `outdoorFrom` moves that to `ceil(coldest / 5) × 5 − 5`, within −40…+40 °C. Only
 * the drawing widens — the plugin is asked for the same points. Non-finite marks are left out;
 * with none beyond the range, or a chart of no range, the chart comes back unchanged. */
export function chartAcross(chart: Chart, outdoors: number[]): Chart {
  if (!Number.isFinite(chart.outdoorFrom) || !Number.isFinite(chart.outdoorTo) || !(chart.outdoorFrom < chart.outdoorTo)) {
    return chart;
  }
  const marks = outdoors.filter((o) => Number.isFinite(o));
  if (!marks.length) return chart;
  const warmest = Math.max(...marks);
  const coldest = Math.min(...marks);
  let { outdoorFrom, outdoorTo } = chart;
  if (warmest > outdoorTo) {
    outdoorTo = Math.max(outdoorTo, Math.min(OUTDOOR_LIMIT, Math.floor(warmest / 5) * 5 + 5));
  }
  if (coldest < outdoorFrom) {
    outdoorFrom = Math.min(outdoorFrom, Math.max(-OUTDOOR_LIMIT, Math.ceil(coldest / 5) * 5 - 5));
  }
  return outdoorFrom === chart.outdoorFrom && outdoorTo === chart.outdoorTo ? chart : { ...chart, outdoorFrom, outdoorTo };
}

// ------------------------------------------- a mixing circuit's curve changed on the page (I28.9)

/** I28.9 (the owner's decision of 2026-12-10, I14.12): a mixing circuit's own curve is set on the
 * page, as the main curve's — its slope and shift. */
export type CircuitParameter = "slope" | "shift";
export const CIRCUIT_PARAMETERS: readonly CircuitParameter[] = ["slope", "shift"];
/** A mixing circuit's curve as drafted on the page. */
export interface CircuitDraft {
  slope: number;
  shift: number;
}
/** Whose curve it is: a mixing circuit's, or (W32) another circuit's or its floor rooms'. */
type CurveOf = "mixing" | WaterOf;
/** The settings' own name of a slope or a shift (`config_flow.py`, `PAGE_CIRCUIT_KEYS`). */
export type CircuitKey = `${CurveOf}_${CircuitParameter}`;

/** The page's form's field of a circuit's slope or shift, by the circuit's ID (`config_flow.py`,
 * `page_circuit_field`): `mixing_slope.circuit_2`, `water_slope.main`, `floor_shift.main`. */
export function circuitField(id: string, key: CircuitParameter, of: CurveOf = "mixing"): string {
  return `${of}_${key}.${id}`;
}

/** The lines whose curve the page may change now: on a curve of their own, with a slope and a
 * shift known, and both named by the plugin's page form — none from an older plugin, which names
 * none. */
export function curveCircuits(settings: CurveSettings, lines: MixingLine[]): MixingLine[] {
  const page = settings.page;
  if (!page) return [];
  return lines.filter(
    (line) =>
      line.settings.mode === "curve" &&
      line.settings.slope != null &&
      line.settings.shift != null &&
      CIRCUIT_PARAMETERS.every((key) => circuitField(line.circuit ?? line.id, key, line.own) in page),
  );
}

/** A circuit parameter's bounds, step and unit as the settings give them (in Home Assistant's
 * unit, I14.13); the main curve's where they send none. */
export function circuitBound(
  settings: CurveSettings,
  id: string,
  key: CircuitParameter,
  of: CurveOf = "mixing",
): PageBound {
  return settings.page?.[circuitField(id, key, of)] ?? boundOf({ ...settings, page: undefined }, key);
}

/** The same of a line drawn, whichever curve it is. */
export function lineBound(settings: CurveSettings, line: MixingLine, key: CircuitParameter): PageBound {
  return circuitBound(settings, line.circuit ?? line.id, key, line.own);
}

/** Each circuit's draft at its saved curve: what control uses now. */
export function circuitDraftsOf(lines: MixingLine[]): Record<string, CircuitDraft> {
  const out: Record<string, CircuitDraft> = {};
  for (const line of lines) {
    const { slope, shift } = line.settings;
    if (slope != null && shift != null) out[line.id] = { slope, shift };
  }
  return out;
}

/** What a circuit's draft changes, parameter by parameter, against its saved curve. */
export function circuitDraftChanges(line: MixingLine, draft: CircuitDraft | undefined): Partial<CircuitDraft> {
  const out: Partial<CircuitDraft> = {};
  if (!draft) return out;
  for (const key of CIRCUIT_PARAMETERS) {
    if (draft[key] !== line.settings[key]) out[key] = draft[key];
  }
  return out;
}

/** What the save sends of the circuits' drafts: by circuit, each change under the settings' own
 * name, in its bound's unit and on its step, as the settings' form takes it (I14.13). A circuit
 * whose draft changes nothing is left out; one and its floor rooms go under the one circuit. */
export function circuitSaves(
  settings: CurveSettings,
  lines: MixingLine[],
  drafts: Record<string, CircuitDraft>,
): Record<string, Partial<Record<CircuitKey, number>>> {
  const out: Record<string, Partial<Record<CircuitKey, number>>> = {};
  for (const line of lines) {
    const changes = circuitDraftChanges(line, drafts[line.id]);
    for (const [key, value] of Object.entries(changes) as [CircuitParameter, number][]) {
      const bound = lineBound(settings, line, key);
      const name: CircuitKey = `${line.own ?? "mixing"}_${key}`;
      (out[line.circuit ?? line.id] ??= {})[name] = stepped(toBound(value, bound), bound);
    }
  }
  return out;
}
