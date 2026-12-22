// The Overview's charts readable on a phone (docs/en/development/plans/plan-i27-overview-chart.md, I27.2,
// I27.3, I27.6): a series grouped in equal slices of time — each slice's lowest, highest and mean,
// drawn as a band and a line —, a value axis that fits what is shown, and hour marks that never
// touch. Pure: no page, no Home Assistant; the values are taken in the unit given.
import type { Series } from "./timeline";

const HOUR_MS = 3600000;
const QUARTER_MS = 15 * 60000;
/** The most slices a chart gets, whatever its width. */
const MAX_SLICES = 2000;
/** The most lines an axis draws: past that, a wild reading would draw one every step up to it. */
const MAX_TICKS = 100;
/** The most hour marks a chart gets, whatever the range and the gap asked. */
const MAX_MARKS = 500;
/** Hour marks' steps, in hours: 1, 2, 3, 6, 12 h, a day, then whole days — doubled past two weeks. */
const MARK_STEPS = [1, 2, 3, 4, 6, 12, 24, 48, 72, 168, 336];
/** The local hours from 1970-01-01 to Monday 1970-01-05: steps of days count from a Monday. */
const MONDAY_HOURS = 96;
/** Room for the rounding of pixels: a gap this short of the one asked still counts as kept. */
const PX_EPSILON = 1e-6;

export interface Slice {
  from: number;
  to: number;
  low: number | null;
  high: number | null;
  mean: number | null;
}

/** A value as the chart takes it: a finite number, else unknown. */
function known(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/** The series in time order, without readings that have no readable time; the caller's left as
 * it was. Readings at the same moment keep their order: the last of them is the one in force. */
function ordered(series: Series): Series {
  const usable = series.filter(([t]) => Number.isFinite(t));
  for (let i = 1; i < usable.length; i++) {
    if (usable[i][0] < usable[i - 1][0]) return usable.sort((a, b) => a[0] - b[0]); // stable
  }
  return usable;
}

/** `count` equal slices of [from, to) (ms). A series is a step series: each point's value holds
 * until the next point (the last until `to`); null is unknown. Per slice: the lowest and highest
 * value in force at any time in it, and the time-weighted mean of the known time; all null where
 * no known value is in force.
 *
 * Readings out of time order are sorted (a copy); readings with no readable time are left out; a
 * value that is not a finite number (NaN, an infinity) is unknown. A value holding for no time — a
 * reading followed at the same moment by another — counts nowhere. A fractional `count` is taken
 * down to whole slices; fewer than one, or a `from` not before `to`, gives none. */
export function slices(series: Series, from: number, to: number, count: number): Slice[] {
  const n = Math.floor(count);
  if (!(n >= 1) || !Number.isFinite(from) || !Number.isFinite(to) || from >= to) return [];
  const span = to - from;
  const edge = (i: number) => (i >= n ? to : from + (span * i) / n);
  const low = new Float64Array(n).fill(Number.POSITIVE_INFINITY);
  const high = new Float64Array(n).fill(Number.NEGATIVE_INFINITY);
  const sum = new Float64Array(n);
  const time = new Float64Array(n);
  const sliceOf = (t: number) => {
    let k = Math.min(n - 1, Math.max(0, Math.floor(((t - from) / span) * n)));
    while (k > 0 && t < edge(k)) k--;
    while (k < n - 1 && t >= edge(k + 1)) k++;
    return k;
  };
  const points = ordered(series);
  for (let i = 0; i < points.length; i++) {
    const value = points[i][1];
    const start = Math.max(points[i][0], from);
    const end = Math.min(i + 1 < points.length ? points[i + 1][0] : to, to);
    if (end <= start || !known(value)) continue;
    for (let k = sliceOf(start); k < n && edge(k) < end; k++) {
      const held = Math.min(end, edge(k + 1)) - Math.max(start, edge(k));
      if (held <= 0) continue;
      if (value < low[k]) low[k] = value;
      if (value > high[k]) high[k] = value;
      sum[k] += value * held;
      time[k] += held;
    }
  }
  const out: Slice[] = [];
  for (let k = 0; k < n; k++) {
    const slice = { from: edge(k), to: edge(k + 1) };
    if (time[k] > 0) {
      // Kept within the slice's own values: rounding never puts the mean outside them.
      const mean = Math.min(high[k], Math.max(low[k], sum[k] / time[k]));
      out.push({ ...slice, low: low[k], high: high[k], mean });
    } else {
      out.push({ ...slice, low: null, high: null, mean: null });
    }
  }
  return out;
}

/** How many slices for a chart `widthPx` wide: one per 2 px, at least 1, at most 2000. */
export function sliceCount(widthPx: number): number {
  if (Number.isNaN(widthPx)) return 1;
  return Math.min(MAX_SLICES, Math.max(1, Math.floor(widthPx / 2)));
}

export interface FittedAxis {
  low: number;
  high: number;
  ticks: number[];
}

/** A number without the noise of binary fractions (0.6000000000000001 is 0.6), and never -0. */
function clean(value: number): number {
  return Number(value.toPrecision(12)) + 0;
}

/** The lines of an axis over [low, high]: every `step` from the first multiple at or above
 * `low`; a step ten times longer, and again, while they would be more than MAX_TICKS. */
function ticksOf(low: number, high: number, step: number): number[] {
  if (!(step > 0) || !Number.isFinite(step) || !Number.isFinite(high - low) || high < low) return [];
  let every = step;
  while ((high - low) / every > MAX_TICKS) every *= 10;
  const out: number[] = [];
  const last = Math.floor(high / every + 1e-9);
  for (let k = Math.ceil(low / every - 1e-9); k <= last; k++) out.push(clean(k * every));
  return out;
}

/** An axis that fits `values` (non-finite ones ignored): low rounded down and high rounded up to
 * `round`, at least `minSpan` tall (widened evenly around the middle, then rounded), ticks every
 * `tickStep` from the first multiple at or above low. No finite value: `fallback`.
 *
 * Widened, the axis is `minSpan` rounded up to `round` tall, its low end the multiple of `round`
 * nearest to where an even widening puts it — so a single 47 °C reads 35–55, not 35–60 —, and
 * never cuts a value off. A `round` that is not a positive number rounds nothing; a `tickStep`
 * that is not draws no lines. */
export function fittedAxis(
  values: number[],
  options: { round: number; minSpan: number; tickStep: number; fallback: [number, number] },
): FittedAxis {
  let min = Number.POSITIVE_INFINITY;
  let max = Number.NEGATIVE_INFINITY;
  for (const value of values) {
    if (!known(value)) continue;
    if (value < min) min = value;
    if (value > max) max = value;
  }
  if (min > max) {
    const [low, high] = options.fallback;
    return { low, high, ticks: ticksOf(low, high, options.tickStep) };
  }
  const round = options.round > 0 && Number.isFinite(options.round) ? options.round : 0;
  const down = (v: number) => (round ? Math.floor(v / round) * round : v);
  const up = (v: number) => (round ? Math.ceil(v / round) * round : v);
  const nearest = (v: number) => (round ? Math.round(v / round) * round : v);
  const minSpan = options.minSpan > 0 && Number.isFinite(options.minSpan) ? options.minSpan : 0;
  let low = down(min);
  let high = up(max);
  if (high - low < minSpan) {
    const tall = round ? Math.ceil(minSpan / round - 1e-9) * round : minSpan;
    low = Math.min(nearest((min + max) / 2 - tall / 2), down(min));
    high = Math.max(low + tall, up(max));
  }
  low = clean(low);
  high = clean(high);
  return { low, high, ticks: ticksOf(low, high, options.tickStep) };
}

const zoneFormatters = new Map<string, Intl.DateTimeFormat>();

/** A formatter of the wall clock in `zone`, the browser's for one this browser does not know. */
function zoneFormatter(zone: string | undefined): Intl.DateTimeFormat {
  const key = zone ?? "";
  let found = zoneFormatters.get(key);
  if (!found) {
    const options: Intl.DateTimeFormatOptions = {
      hourCycle: "h23",
      year: "numeric",
      month: "numeric",
      day: "numeric",
      hour: "numeric",
      minute: "numeric",
      second: "numeric",
    };
    try {
      found = new Intl.DateTimeFormat("en-US", { ...options, timeZone: zone });
    } catch {
      found = new Intl.DateTimeFormat("en-US", options);
    }
    zoneFormatters.set(key, found);
  }
  return found;
}

/** How far the wall clock in `zone` is ahead of UTC at `t`, in ms. */
function offsetAt(t: number, zone: string | undefined): number {
  const parts: Record<string, number> = {};
  for (const part of zoneFormatter(zone).formatToParts(t)) parts[part.type] = Number(part.value);
  const wall = Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute, parts.second);
  return wall - Math.floor(t / 1000) * 1000;
}

/** The first moment at or after `t` when the wall clock in `zone` shows a whole hour; `Infinity`
 * where none comes within two days (no zone does that). */
function nextWholeHour(t: number, zone: string | undefined): number {
  let offset = offsetAt(t, zone);
  for (let tries = 0; tries < 3; tries++) {
    const candidate = Math.ceil((t + offset) / HOUR_MS) * HOUR_MS - offset;
    const there = offsetAt(candidate, zone);
    if (there === offset) return candidate;
    offset = there; // the clocks change before it: again with the offset after the change
  }
  // A change of the clocks the above does not settle (one by half an hour, say): every quarter
  // hour, on which every zone's whole hours fall.
  for (let at = Math.ceil(t / QUARTER_MS) * QUARTER_MS; at < t + 48 * HOUR_MS; at += QUARTER_MS) {
    if ((at + offsetAt(at, zone)) % HOUR_MS === 0) return at;
  }
  return Number.POSITIVE_INFINITY;
}

/** Times (ms) for hour marks over [from, to] on a chart `widthPx` wide: on whole hours in
 * `timeZone` (Home Assistant's; undefined = the browser's), the step the smallest of 1, 2, 3, 6, 12,
 * 24 h (then whole days) that keeps marks at least `minGapPx` apart; never a mark within
 * `minGapPx / 2` of `to`, where the chart writes "now".
 *
 * A step of hours falls on the local hours it divides (every 3 h: 00:00, 03:00 …), one of days on
 * local midnights counted from a Monday (every 7 days: Mondays). The day the clocks change, the
 * marks stay on whole local hours; one that comes too close to the mark before it — 03:00 two hours
 * after 00:00 the day the clocks go forward — is left out. Never more than 500 marks. No marks for
 * a `from` not before `to`, or a width that is not a positive number; a zone this browser does not
 * know is the browser's own. */
export function hourMarks(from: number, to: number, widthPx: number, minGapPx: number, timeZone?: string): number[] {
  if (!Number.isFinite(from) || !Number.isFinite(to) || from >= to) return [];
  if (!(widthPx > 0) || !Number.isFinite(widthPx)) return [];
  const gap = minGapPx > 0 && Number.isFinite(minGapPx) ? minGapPx : 0;
  const span = to - from;
  const pxPerMs = widthPx / span;
  const fits = (hours: number) =>
    hours * HOUR_MS * pxPerMs >= gap - PX_EPSILON && span / (hours * HOUR_MS) <= MAX_MARKS;
  let step = MARK_STEPS.find(fits) ?? MARK_STEPS[MARK_STEPS.length - 1];
  while (!fits(step) && Number.isFinite(step)) step *= 2;
  if (!Number.isFinite(step)) return [];

  const marks: number[] = [];
  let t = nextWholeHour(from, timeZone);
  for (let guard = 0; t <= to && guard < 4 * MAX_MARKS + 100; guard++) {
    const localHour = Math.round((t + offsetAt(t, timeZone)) / HOUR_MS) - MONDAY_HOURS;
    const past = ((localHour % step) + step) % step;
    if (past === 0) marks.push(t);
    // On to the next hour of the step: by real time two hours short of it, then hour by hour, so
    // that a change of the clocks (an hour at most) never skips it.
    const ahead = past === 0 ? step : step - past;
    t = nextWholeHour(t + Math.max(0, ahead - 2) * HOUR_MS + 1, timeZone);
  }

  const out: number[] = [];
  for (const mark of marks) {
    if ((to - mark) * pxPerMs < gap / 2) continue;
    if (out.length && (mark - out[out.length - 1]) * pxPerMs < gap - PX_EPSILON) continue;
    out.push(mark);
  }
  return out;
}

type Point = [x: string, y: string];

/** Adds a point to a path's points, merging it into a level stretch it continues (the points go
 * one way, left to right or right to left) and dropping one that repeats the last. */
function addPoint(points: Point[], point: Point): void {
  const last = points[points.length - 1];
  if (last && last[0] === point[0] && last[1] === point[1]) return;
  const before = points[points.length - 2];
  if (last && before && before[1] === last[1] && last[1] === point[1]) points[points.length - 1] = point;
  else points.push(point);
}

function pathOf(points: Point[]): string {
  return points.map(([x, y], i) => `${i ? "L" : "M"}${x} ${y}`).join("");
}

/** SVG path data for a band (low to high) and the mean line of `slices`, x and y mapping time and
 * value to px; a slice with no value breaks both (no line across missing data). Empty strings when
 * nothing is known.
 *
 * The band is each slice's box, from its lowest to its highest across its time, joined into one
 * shape per stretch of known slices. The mean line runs through each slice's middle, from the
 * stretch's start to its end. A slice with any of its three values missing, or one `x` or `y`
 * cannot place, is a gap. Coordinates to 0.1 px, as the page's other paths. */
export function slicePaths(
  slices: Slice[],
  x: (t: number) => number,
  y: (v: number) => number,
): { band: string; mean: string } {
  interface Placed {
    x0: number;
    x1: number;
    middle: number;
    low: number;
    high: number;
    mean: number;
  }
  const f = (v: number) => v.toFixed(1);
  let band = "";
  let mean = "";
  let run: Placed[] = [];
  const flush = () => {
    if (!run.length) return;
    const top: Point[] = [];
    for (const s of run) {
      addPoint(top, [f(s.x0), f(s.high)]);
      addPoint(top, [f(s.x1), f(s.high)]);
    }
    const bottom: Point[] = [];
    for (let i = run.length - 1; i >= 0; i--) {
      addPoint(bottom, [f(run[i].x1), f(run[i].low)]);
      addPoint(bottom, [f(run[i].x0), f(run[i].low)]);
    }
    const turn = top[top.length - 1];
    if (turn[0] === bottom[0][0] && turn[1] === bottom[0][1]) bottom.shift();
    band += `${pathOf([...top, ...bottom])}Z`;
    const line: Point[] = [[f(run[0].x0), f(run[0].mean)]];
    for (const s of run) addPoint(line, [f(s.middle), f(s.mean)]);
    const last = run[run.length - 1];
    addPoint(line, [f(last.x1), f(last.mean)]);
    mean += pathOf(line);
    run = [];
  };
  for (const slice of slices) {
    const { low, high, mean: average } = slice;
    if (!known(low) || !known(high) || !known(average)) {
      flush();
      continue;
    }
    const placed: Placed = {
      x0: x(slice.from),
      x1: x(slice.to),
      middle: x((slice.from + slice.to) / 2),
      low: y(low),
      high: y(high),
      mean: y(average),
    };
    if (!Object.values(placed).every(known)) {
      flush();
      continue;
    }
    run.push(placed);
  }
  flush();
  return { band, mean };
}
