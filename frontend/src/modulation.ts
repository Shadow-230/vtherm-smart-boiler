// The burner's modulation (plan-i14-first-configuration.md, the owner's request of 2026-11-29): the value now, the
// day's highest, the mean while burning, and the last 24 h from the same recorded history the 24 h
// card reads (`watchedEntities` holds the boiler's signals). Pure: the card draws what it returns.
// No limit line: the plugin's modulation cap is gone for good (the owner's decision 4).
import { numberOf, pickedId } from "./format";
import { numbers, stretches, type History, type Series } from "./timeline";
import type { HassEntity, Installation } from "./types";

/** The y axis: 0–100 %, a line every 20 %. */
export const PERCENT_TICKS = [0, 20, 40, 60, 80, 100];

/** The modulation now: its value, the burner off (the flame signal says so), not known, or its
 * signal not mapped in the settings. */
export type ModulationNow =
  | { kind: "value"; value: number }
  | { kind: "off" }
  | { kind: "unknown" }
  | { kind: "not_mapped" };

export function modulationNow(
  installation: Installation,
  states: Record<string, HassEntity>,
): ModulationNow {
  const id = installation.signals.modulation;
  if (!pickedId(id)) return { kind: "not_mapped" };
  const flame = installation.signals.flame;
  if (flame && states[flame]?.state === "off") return { kind: "off" };
  const value = numberOf(states[id]?.state);
  return value == null ? { kind: "unknown" } : { kind: "value", value };
}

export interface ModulationDay {
  /** What the line draws: the recorded values, `null` — a break, never a dive to 0 — wherever
   * the flame was not on. Without a recorded flame, the values as recorded. */
  series: Series;
  /** Whether the flame's record bounds the line: the breaks and the mean need it. */
  byFlame: boolean;
  /** The stretches the flame was off: a moment picked in one reads "burner off". (No band is
   * drawn for them: a burner cycling all day striped the chart.) */
  off: [start: number, end: number][];
  /** The day's highest drawn value and the moment it was first reached. */
  highest: { t: number; value: number } | null;
  /** The time-weighted mean of the time burning; `null` without the flame's record. */
  mean: number | null;
}

/** The modulation of `from`–`to` from the recorded history. */
export function modulationDay(
  installation: Installation,
  history: History,
  from: number,
  to: number,
): ModulationDay {
  const values = numbers(history[installation.signals.modulation ?? ""]);
  const flame = history[installation.signals.flame ?? ""];
  const byFlame = Boolean(flame?.length);
  const series = byFlame ? whileOn(values, flame.map((s) => [s.t, s.state])) : values;
  return {
    series,
    byFlame,
    off: byFlame ? stretches(flame, from, to, (state) => state === "off") : [],
    highest: highestOf(series, from, to),
    mean: byFlame ? meanOf(series, from, to) : null,
  };
}

/** The values where the flame is on, `null` elsewhere: both records walked once, each change of
 * either a new step. */
function whileOn(values: Series, flame: [number, string][]): Series {
  const times = [...new Set([...values.map(([t]) => t), ...flame.map(([t]) => t)])].sort((a, b) => a - b);
  const out: Series = [];
  let v = -1;
  let f = -1;
  for (const t of times) {
    while (v + 1 < values.length && values[v + 1][0] <= t) v++;
    while (f + 1 < flame.length && flame[f + 1][0] <= t) f++;
    const on = f >= 0 && flame[f][1] === "on";
    out.push([t, on && v >= 0 ? values[v][1] : null]);
  }
  return out;
}

/** Each step of a series inside `from`–`to`: its value, held from `start` to `end`. */
function steps(series: Series, from: number, to: number): { start: number; end: number; value: number }[] {
  const out: { start: number; end: number; value: number }[] = [];
  for (let i = 0; i < series.length; i++) {
    const [t, value] = series[i];
    const end = Math.min(to, i + 1 < series.length ? series[i + 1][0] : to);
    const start = Math.max(from, t);
    if (value != null && end > start) out.push({ start, end, value });
  }
  return out;
}

function highestOf(series: Series, from: number, to: number): { t: number; value: number } | null {
  let best: { t: number; value: number } | null = null;
  for (const step of steps(series, from, to)) {
    if (!best || step.value > best.value) best = { t: step.start, value: step.value };
  }
  return best;
}

function meanOf(series: Series, from: number, to: number): number | null {
  let sum = 0;
  let time = 0;
  for (const step of steps(series, from, to)) {
    sum += step.value * (step.end - step.start);
    time += step.end - step.start;
  }
  return time > 0 ? sum / time : null;
}

/** The value drawn at `t`, `null` in a break; and whether the flame was off then. */
export function modulationAt(day: ModulationDay, t: number): { value: number | null; off: boolean } {
  let value: number | null = null;
  for (const [time, v] of day.series) {
    if (time > t) break;
    value = v;
  }
  return { value, off: day.off.some(([a, b]) => a <= t && t < b) };
}

/** Where `t` and a percentage fall in a `width` × `height` box over `from`–`to` and 0–100 %
 * (a value outside 0–100 drawn at its edge). */
export function place(t: number, value: number, from: number, to: number, width: number, height: number): [number, number] {
  const x = ((Math.min(to, Math.max(from, t)) - from) / (to - from)) * width;
  const y = ((100 - Math.min(100, Math.max(0, value))) / 100) * height;
  return [x, y];
}

/** The line and the area under it, in a `width` × `height` box: each value held until the next,
 * as Home Assistant's states are, and broken wherever it is `null`. */
export function modulationPaths(
  series: Series,
  from: number,
  to: number,
  width: number,
  height: number,
): { line: string; area: string } {
  let line = "";
  let area = "";
  let run: [number, number][] = [];
  const close = () => {
    if (run.length) {
      const pts = run.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`);
      line += `M${pts.join("L")}`;
      area += `M${run[0][0].toFixed(1)} ${height}L${pts.join("L")}L${run[run.length - 1][0].toFixed(1)} ${height}Z`;
    }
    run = [];
  };
  let lastEnd: number | null = null;
  for (const step of steps(series, from, to)) {
    if (lastEnd !== step.start) close(); // a break before this step
    const [x1, y] = place(step.start, step.value, from, to, width, height);
    const [x2] = place(step.end, step.value, from, to, width, height);
    run.push([x1, y], [x2, y]);
    lastEnd = step.end;
  }
  close();
  return { line, area };
}

/** The share of `from`–`to` at `t`, in percent, for a mark laid over the chart. */
export function shareOf(t: number, from: number, to: number): number {
  return ((Math.min(to, Math.max(from, t)) - from) / (to - from)) * 100;
}

