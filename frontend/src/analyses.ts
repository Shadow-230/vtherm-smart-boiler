// What the Analyses tab draws from the plugin's days (vtherm_smart_boiler/days): the burner's
// heating starts of the last four weeks, day by day and hour by hour, with their means
// (docs/en/development/plans/plan-w63-analyses-tab.md, W63-D3, D4), and the energy signature as the
// plugin fitted it, placed on the chart, with the sentence its result reads as (W63-D12). The fits
// and the counts are the plugin's own; only means and places are reckoned here. Pure.
import { pickableDays } from "./range";
import { hourOf } from "./time";
import type { Installation } from "./types";

export interface SignatureDay {
  start: number;
  outdoor: number;
  gas: number;
  controlled: boolean;
  fitted: boolean;
}

export interface SignatureLine {
  slope: number;
  intercept: number;
  low: number;
  high: number;
  days: number;
  r_squared: number;
  balance: number;
}

export interface SignatureFit {
  line: SignatureLine | null;
  reason: string | null;
  /** The group's heating days and the kelvins their outdoor temperatures spread over (`null`
   * without a day); missing from an older plugin. */
  days?: number;
  spread_k?: number | null;
}

/** The two lines compared at one temperature: each with its likely (95 %) range, the change
 * with its range (none where the watched range reaches zero), and whether the ranges part —
 * `shown` false: no difference the days can show. */
export interface Comparison {
  outdoor: number;
  observing: number;
  control: number;
  change: number;
  observing_low: number;
  observing_high: number;
  control_low: number;
  control_high: number;
  change_low: number | null;
  change_high: number | null;
  shown: boolean;
}

export interface Signature {
  days: SignatureDay[];
  observing: SignatureFit;
  control: SignatureFit;
  comparison: Comparison | null;
  /** The fit's rules: the heating days and the spread of outdoor temperature a line needs. */
  min_days?: number;
  min_spread_k?: number;
  /** The days left out for their gas source; missing from an older plugin. */
  left_out?: number;
}

export interface StoredDay {
  start: number;
  end: number;
  starts: number;
  hourly_starts?: number[] | null;
  /** How much of the day was seen, s. */
  observed_s?: number | null;
  /** The day's mean outdoor temperature, °C. */
  outdoor_mean?: number | null;
  /** The hours from the day's start not known whole; `null` for a day kept before they were. */
  unseen_hours?: number[] | null;
  /** The day's heating burns cut short and their burn time (s): the Burner tab's days (I18.4). */
  short_burns?: number;
  burn_s?: number;
}

export interface DaysAnswer {
  days: StoredDay[];
  signature?: Signature;
  gas_unit?: string | null;
  /** Where the gas comes from: "meter", "modulation", "none", "off", "not_offered"; missing from
   * an older plugin. */
  gas_source?: string | null;
  /** Whether the settings offer the gas rates in place of a meter. */
  gas_rates_offered?: boolean;
}

function isMapping(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function finite(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function isCount(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 0;
}

/** The furthest moment a `Date` can hold, ms. */
const LAST_MOMENT = 8.64e15;

/** A stored Unix time in ms; `null` for none the browser can show. */
function momentOf(value: unknown): number | null {
  const seconds = finite(value);
  return seconds !== null && Math.abs(seconds * 1000) <= LAST_MOMENT ? seconds * 1000 : null;
}

// ------------------------------------------------------------------------------ the axes

/** The change's likely range as two shares of the watched gas, smaller first, both on the
 * side of the change (less: both the shares less); `null` where there is none to show — the
 * ranges overlap, or the watched range reaches zero. */
export function changeRange(compared: Comparison): [number, number] | null {
  const { change_low: low, change_high: high } = compared;
  if (!compared.shown || low == null || high == null) return null;
  return compared.change <= 0 ? [Math.abs(high), Math.abs(low)] : [low, high];
}

/** "Nice" ends and steps for an axis over [low, high]: the ends rounded out to the step. */
export function niceAxis(low: number, high: number, ticks = 5): { low: number; high: number; step: number } {
  if (!(high > low)) {
    high = low + 1;
  }
  const raw = (high - low) / ticks;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? 10 * power;
  return { low: Math.floor(low / step) * step, high: Math.ceil(high / step) * step, step };
}

/** The signature chart's ranges: every day, the lines' ends and zero gas included. */
export function signatureRanges(signature: Signature): { x: [number, number]; y: [number, number] } {
  const xs = signature.days.map((d) => d.outdoor);
  const ys = signature.days.map((d) => d.gas);
  for (const fit of [signature.observing, signature.control]) {
    if (fit.line) {
      xs.push(fit.line.low, fit.line.high);
      ys.push(fit.line.intercept + fit.line.slope * fit.line.low);
    }
  }
  if (!xs.length) return { x: [-10, 20], y: [0, 10] };
  const x = niceAxis(Math.min(...xs) - 1, Math.max(...xs) + 1);
  const y = niceAxis(0, Math.max(...ys, 0.1));
  return { x: [x.low, x.high], y: [0, y.high] };
}

/** The ticks of an axis over [low, high]. */
export function axisTicks(low: number, high: number, count = 5): number[] {
  const { step } = niceAxis(low, high, count);
  const out: number[] = [];
  for (let v = Math.ceil(low / step - 1e-9) * step; v <= high + 1e-9; v += step) out.push(Math.round(v * 1e6) / 1e6 || 0); // never "-0"
  return out;
}

/** The decimals an axis's ticks need, by their step: 2.5 one, 0.25 two, 5 none. */
export function tickDigits(step: number): number {
  let digits = 0;
  while (digits < 6 && Math.abs(step * 10 ** digits - Math.round(step * 10 ** digits)) > 1e-6) digits += 1;
  return digits;
}

const HALF_STEPS = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10];

/** The ticks of a scale of counts from 0 that holds `most`: whole numbers, 0 and the top, with
 * the one half way between where that is whole too. The last is the scale's top. */
export function countTicks(most: number): number[] {
  if (!(most > 1)) return [0, 1];
  const power = 10 ** Math.floor(Math.log10(most / 2));
  const steps = [power, power * 10].flatMap((p) => HALF_STEPS.map((m) => Math.round(m * p * 10) / 10));
  const half = steps.find((step) => step >= 1 && Number.isInteger(step) && step * 2 >= most) ?? Math.ceil(most / 2);
  return [0, half, half * 2];
}

// ------------------------------------------------------------------------------ the days

/** The days drawn, the days of a week, and the whole days a mean needs. */
export const SLOTS = 28;
export const WEEK_DAYS = 7;
export const WHOLE_DAYS_NEEDED = 4;
/** The share of a day that was seen for it to count as whole. */
export const WHOLE_DAY = 0.9;

export type DayState = "whole" | "part" | "none";

/** One day of the chart, whether the plugin kept it or not. */
export interface DaySlot {
  /** "YYYY-MM-DD" in Home Assistant's zone. */
  date: string;
  start: number; // ms
  state: DayState;
  starts: number | null;
  outdoor: number | null;
  day: StoredDay | null;
}

function dayState(day: StoredDay): DayState {
  const [observed, end] = [finite(day.observed_s), finite(day.end)];
  if (observed === null || end === null || end <= day.start) return "part";
  return observed >= WHOLE_DAY * (end - day.start) ? "whole" : "part";
}

/** The last `SLOTS` days, oldest first, without today: up to yesterday where its summary is kept,
 * else to the day before, from the oldest kept among them. A day without a summary keeps its
 * place, as `none`; so does one whose summary cannot be read. */
export function daySlots(days: StoredDay[], now: number, zone?: string): DaySlot[] {
  const past = pickableDays(now, zone, SLOTS + 2).slice(0, -1);
  const kept = past.map((): StoredDay | null => null);
  for (const day of days) {
    if (!isMapping(day) || !isCount(day.starts)) continue;
    const start = momentOf(day.start);
    if (start === null) continue;
    const at = past.findIndex((slot) => start >= slot.start && start < slot.end);
    if (at < 0) continue;
    const other = kept[at];
    // Two summaries of one date: the one from the date's own start, else the later one.
    const better = other === null || start === past[at].start || (other.start * 1000 !== past[at].start && day.start > other.start);
    if (better) kept[at] = day;
  }
  const end = kept[past.length - 1] ? past.length : past.length - 1;
  const first = kept.findIndex((day, k) => k >= end - SLOTS && k < end && day !== null);
  if (first < 0) return [];
  return past.slice(first, end).map((slot, k) => {
    const day = kept[first + k];
    return {
      date: slot.date,
      start: slot.start,
      state: day ? dayState(day) : "none",
      starts: day ? day.starts : null,
      outdoor: day ? finite(day.outdoor_mean) : null,
      day,
    };
  });
}

/** The means over the whole days of some slots; `null` over fewer than `WHOLE_DAYS_NEEDED`. */
export interface Means {
  whole: number;
  starts: number | null;
  outdoor: number | null;
}

function meanOf(values: number[]): number | null {
  return values.length < WHOLE_DAYS_NEEDED ? null : values.reduce((sum, v) => sum + v, 0) / values.length;
}

export function meansOf(slots: DaySlot[]): Means {
  const whole = slots.filter((slot) => slot.state === "whole");
  const known = (values: (number | null)[]) => values.filter((v) => v !== null);
  return {
    whole: whole.length,
    starts: meanOf(known(whole.map((slot) => slot.starts))),
    outdoor: meanOf(known(whole.map((slot) => slot.outdoor))),
  };
}

/** The last 7 days. */
export function lastWeek(slots: DaySlot[]): DaySlot[] {
  return slots.slice(-WEEK_DAYS);
}

/** The 7 days before them. */
export function weekBefore(slots: DaySlot[]): DaySlot[] {
  return slots.slice(-2 * WEEK_DAYS, -WEEK_DAYS);
}

/** The decimals a mean is written with: none from 9.95 up and for nothing at all, two below 0.05 —
 * a bar that is drawn never reads as 0 —, else one. */
export function meanDigits(mean: number): number {
  if (mean >= 9.95 || mean === 0) return 0;
  return mean < 0.05 ? 2 : 1;
}

// ------------------------------------------------------------------------------ the hours

export type HourState = "known" | "part" | "none";

/** A clock hour's starts, or their mean: `part`, where only some of the hour was seen, with the
 * starts seen; `none`, where nothing is known, without a count. */
export interface HourBar {
  count: number | null;
  state: HourState;
}

/** The most hours a day has. */
const LONGEST_DAY = 26;
const LAST_HOUR = 25;

const noHours = (): HourBar[] => Array.from({ length: 24 }, () => ({ count: null, state: "none" }));

/** The hours not known whole as the plugin stored them; `null` for none stored, or no such list. */
function unseenHours(value: unknown): Set<number> | null {
  if (!Array.isArray(value)) return null;
  const hours = new Set<number>(value);
  const right = hours.size === value.length && value.every((hour) => isCount(hour) && hour <= LAST_HOUR);
  return right ? hours : null;
}

/** A day's starts by clock hour in `zone`: each hour from the day's start goes to its clock hour,
 * so a day of 23 or 25 hours lands right — a repeated hour adds up, one the clocks skip is
 * `none`. */
export function dayHours(slot: DaySlot, zone?: string): HourBar[] {
  const bars = noHours();
  const counts: unknown = slot.day?.hourly_starts;
  if (!slot.day || !Array.isArray(counts) || counts.length > LONGEST_DAY || !counts.every(isCount)) return bars;
  const unseen = unseenHours(slot.day.unseen_hours);
  const seen = (k: number) => (unseen ? !unseen.has(k) : slot.state === "whole");
  const found = new Map<number, { count: number; whole: boolean }>();
  for (const [k, count] of counts.entries()) {
    const hour = hourOf((slot.day.start + k * 3600) * 1000, zone);
    const before = found.get(hour);
    found.set(hour, { count: (before?.count ?? 0) + count, whole: (before?.whole ?? true) && seen(k) });
  }
  for (const [hour, { count, whole }] of found) {
    if (whole) bars[hour] = { count, state: "known" };
    else if (count > 0) bars[hour] = { count, state: "part" };
  }
  return bars;
}

/** The mean starts of each clock hour over the whole days that know it, `WHOLE_DAYS_NEEDED` or
 * more; `none` over fewer. */
export function hourProfile(slots: DaySlot[], zone?: string): HourBar[] {
  const days = slots.filter((slot) => slot.state === "whole").map((slot) => dayHours(slot, zone));
  return noHours().map((none, hour) => {
    const known = days.map((bars) => bars[hour]).filter((bar) => bar.state === "known");
    const mean = meanOf(known.map((bar) => bar.count ?? 0));
    return mean === null ? none : { count: mean, state: "known" };
  });
}

// ------------------------------------------------------------------------------ the signature

export type Group = "observing" | "control";
export const GROUPS = ["observing", "control"] as const satisfies readonly Group[];

/** What the signature's sentence says: `percent`, `from` and `to` as whole percents. */
export type Verdict =
  | { kind: "less" | "more"; percent: number; from: number; to: number }
  | { kind: "none" | "no_overlap" | "unknown" }
  | { kind: "too_few_days"; group: Group | "both"; observing: number; control: number }
  | { kind: "too_little_spread"; group: Group; spread: number }
  | { kind: "not_heating" | "too_scattered"; group: Group };

/** A group's line; `null` where it has none, or a number of it that cannot be drawn. */
function lineOf(fit: SignatureFit | null | undefined): SignatureLine | null {
  const line = fit?.line;
  if (!line) return null;
  return [line.slope, line.intercept, line.low, line.high].every((v) => finite(v) !== null) ? line : null;
}

/** The signature as it can be drawn: the days with a time, an outdoor temperature and gas, the
 * lines whole; `null` without a day. */
export function drawnSignature(signature: Signature | null | undefined): Signature | null {
  if (!isMapping(signature) || !Array.isArray(signature.days)) return null;
  const days = signature.days.filter(
    (day) => isMapping(day) && momentOf(day.start) !== null && finite(day.outdoor) !== null && finite(day.gas) !== null,
  );
  if (!days.length) return null;
  const fit = (group: Group): SignatureFit => ({ ...signature[group], reason: signature[group]?.reason ?? null, line: lineOf(signature[group]) });
  return { ...signature, days, observing: fit("observing"), control: fit("control"), comparison: signature.comparison ?? null };
}

/** The days left out for their gas source; 0 where the plugin does not say. */
export function leftOut(signature: Signature | null | undefined): number {
  const count: unknown = isMapping(signature) ? signature.left_out : null;
  return isCount(count) ? count : 0;
}

/** The sentence the signature's result reads as: the comparison where there is one, else why
 * there is none yet. */
export function verdictOf(signature: Signature): Verdict {
  const compared = signature.comparison;
  if (compared) {
    const range = changeRange(compared);
    const percent = Math.round(Math.abs(compared.change) * 100);
    if (!range || !(percent > 0) || !range.every((v) => finite(v) !== null)) return { kind: "none" };
    const [from, to] = range.map((v) => Math.round(v * 100));
    if (compared.change > 0) return { kind: "more", percent, from, to };
    const whole = (v: number) => Math.min(100, v); // no less than all of it
    return { kind: "less", percent: whole(percent), from: whole(from), to: whole(to) };
  }
  const lines = { observing: lineOf(signature.observing), control: lineOf(signature.control) };
  if (lines.observing && lines.control) {
    const shared = Math.max(lines.observing.low, lines.control.low) <= Math.min(lines.observing.high, lines.control.high);
    return { kind: shared ? "unknown" : "no_overlap" };
  }
  return missingLine(signature, GROUPS.filter((group) => !lines[group]));
}

/** Why there is no comparison, from the groups without a line. */
function missingLine(signature: Signature, without: Group[]): Verdict {
  const because = (reason: string) => without.filter((group) => signature[group]?.reason === reason);
  const few = because("too_few_days");
  if (few.length) {
    const [observing, control] = GROUPS.map((group) => finite(signature[group]?.days));
    const group = few.length > 1 ? "both" : few[0];
    const known = (group === "control" || observing !== null) && (group === "observing" || control !== null);
    if (!known) return { kind: "unknown" };
    return { kind: "too_few_days", group, observing: observing ?? 0, control: control ?? 0 };
  }
  const [alike] = because("too_little_spread");
  if (alike) {
    const spread = finite(signature[alike].spread_k);
    return spread === null ? { kind: "unknown" } : { kind: "too_little_spread", group: alike, spread };
  }
  for (const kind of ["not_heating", "too_scattered"] as const) {
    const [group] = because(kind);
    if (group) return { kind, group };
  }
  return { kind: "unknown" };
}

/** What the signature's empty line says, as the keys of its texts in their order: what to pick
 * in the settings, else that no day is there yet; last the days left out. */
export function emptySignature(answer: DaysAnswer, installation: Installation): string[] {
  if (!installation.signals?.flame) return ["empty_no_flame"];
  const out: string[] = [];
  const source = answer.gas_source;
  if (source === "off" || source === "none") {
    out.push(`empty_gas_${source}`);
    if (answer.gas_rates_offered === true) out.push("empty_gas_rates");
  } else if (source === "not_offered") {
    out.push("empty_gas_not_offered");
  }
  if (!installation.signals.outdoor && !installation.weather) out.push("empty_no_outdoor");
  if (!out.length) out.push("no_days");
  if (leftOut(answer.signature) > 0) out.push("left_out");
  return out;
}
