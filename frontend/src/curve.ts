// The curve card's arithmetic (docs/en/development/plans/plan-0.2-i10.md, I10.3c): where things
// fall on the chart, "where we are" from the control state, and the last days' decisions from the
// recorder. The curve's points themselves come from the plugin (vtherm_smart_boiler/curve): the
// page never computes a curve of its own — only where a draft's handle sits at the design point.
import type { CurveSettings, HassEntity, PageBound } from "./types";
import { attributeCelsius, differenceToShown, fromShown, temperatureUnit, toShown } from "./units";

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

/** The chart's ranges: down past the design point's frost, up to 20 °C outdoors; the water from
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

/** A point's place as shares of the chart (0–1, left to right and top to bottom): warmer to the
 * left and colder to the right, as boiler manuals draw a heating curve — it rises to the right. */
export function place(chart: Chart, outdoor: number, water: number): { x: number; y: number } {
  return {
    x: (chart.outdoorTo - outdoor) / (chart.outdoorTo - chart.outdoorFrom),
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

/** One recorded state of the control state sensor, as Home Assistant's history answers it. */
export interface Recorded {
  s: string;
  a?: Record<string, unknown>;
  lu: number;
}

/** The decisions of the last days while heating, at most one an hour — the dots beside the
 * curve, where the water really went. */
export function pastDecisions(states: Recorded[]): Point[] {
  const out: Point[] = [];
  let lastHour = Number.NEGATIVE_INFINITY;
  let attributes: Record<string, unknown> = {};
  for (const state of states) {
    if (state.a) attributes = state.a;
    if (state.s !== "heating") continue;
    const outdoor = num(attributes.curve_outdoor) == null ? null : attributeCelsius(attributes.curve_outdoor);
    const water = num(attributes.target) == null ? null : attributeCelsius(attributes.target);
    const hour = Math.floor(state.lu / 3600);
    if (outdoor == null || water == null || hour === lastHour) continue;
    lastHour = hour;
    out.push([outdoor, water]);
  }
  return out;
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
