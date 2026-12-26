// The boiler's alarms and warnings as the plugin answers them for the VTherm Dashboard's Overview
// (docs/en/development/plans/plan-vd-vtherm-dashboard.md, VD3; `vtherm_smart_boiler/alarms`): the
// alarms on now, alarms above warnings, the ones that cannot be judged, and the check points.
// The plugin judges everything; this only counts what it says and sums it up. Pure.
import { IncompleteAnswer, listIn } from "./errors";
import type { Why } from "./why";

/** One alarm on now, at the plugin's own level. */
export interface AlarmNow {
  key: string;
  level: "alarm" | "warning";
  entity_id: string | null;
  /** Why it is held through a gap (`held`), as its entity says. */
  reason: string | null;
  /** What it found: the long burn's class, frequent starts' likely cause, the outdoor check's. */
  finding: string | null;
  /** Its limit in Home Assistant's unit, as its entity shows it. */
  limit: number | null;
  /** When it came on, seconds since the epoch, where the journal knows it. */
  since: number | null;
  why: Why | null;
}

export type CheckState = "ok" | "problem" | "unknown" | "off" | "not_set_up";

/** A check point: the boiler link, the signals, the boiler's fault, the pressure, control's
 * state, the verdict — with what it names (signals, alarms, a mode, a verdict) and the pressure's
 * value in bar. */
export interface CheckPoint {
  key: string;
  state: CheckState;
  codes: string[];
  value: number | null;
}

/** I31.10: what a trend lacks to be judged — the window short of samples (the recent one, its
 * length in hours, or the baseline, days 4 to 8 before), how many it has and how many it needs. */
export interface Shortfall {
  window: "recent" | "baseline";
  samples: number;
  needed: number;
  hours: number | null;
}

export interface AlarmsView {
  alarms: AlarmNow[];
  /** The alarms that cannot be judged now, by key. */
  unknown: string[];
  /** I31.10: what each of them that is a trend lacks, by key. */
  shortfalls: Record<string, Shortfall>;
  checks: CheckPoint[];
}

const count = (value: unknown): value is number =>
  typeof value === "number" && Number.isInteger(value) && value >= 0;

/** I31.10: a shortfall as the plugin sends it, or `null` for anything else — a wrong window, a
 * count that is no whole number, needing no more than it has, hours that are no number. */
export function shortfallOf(value: unknown): Shortfall | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return null;
  const { window, samples, needed, hours } = value as Record<string, unknown>;
  if (window !== "recent" && window !== "baseline") return null;
  if (!count(samples) || !count(needed) || needed <= samples) return null;
  const length = typeof hours === "number" && Number.isFinite(hours) && hours > 0 ? hours : null;
  if (hours != null && length == null) return null;
  return { window, samples, needed, hours: length };
}

/** What an alarm says of itself: a text; `null` for anything else, so its line is left out. */
const said = (value: unknown): string | null => (typeof value === "string" ? value : null);

/** The plugin's answer, with every part the widgets read; any other is incomplete. The
 * shortfalls are a help, not a part: a plugin from before has none, and a wrong one is left
 * out; so is an alarm's reason or finding that is no text. */
export function alarmsOf(answer: unknown): AlarmsView {
  const alarms = listIn<AlarmNow>(answer, "alarms");
  const unknown = listIn<string>(answer, "unknown");
  const checks = listIn<CheckPoint>(answer, "checks");
  if (!alarms.every((a) => typeof a?.key === "string" && (a.level === "alarm" || a.level === "warning"))) {
    throw new IncompleteAnswer("alarms");
  }
  if (!checks.every((c) => typeof c?.key === "string" && typeof c.state === "string" && Array.isArray(c.codes))) {
    throw new IncompleteAnswer("checks");
  }
  const sent = (answer as Record<string, unknown>).shortfalls;
  const shortfalls: Record<string, Shortfall> = {};
  if (typeof sent === "object" && sent !== null && !Array.isArray(sent)) {
    for (const [key, value] of Object.entries(sent)) {
      const short = unknown.includes(key) ? shortfallOf(value) : null;
      if (short) shortfalls[key] = short;
    }
  }
  return { alarms: alarms.map((a) => ({ ...a, reason: said(a.reason), finding: said(a.finding) })), unknown, shortfalls, checks };
}

/** I31.10: the words for what a trend lacks — still readings for the pressure, the burner's
 * pauses while asked for the hysteresis, samples for any other. */
export function shortfallText(
  t: (key: string, values?: Record<string, string>) => string,
  key: string,
  short: Shortfall,
): string {
  const what = key === "alarm_pressure_falling" ? "readings" : key === "alarm_hysteresis_drift" ? "pauses" : "samples";
  const values = { samples: String(short.samples), needed: String(short.needed) };
  if (short.window === "baseline") return t(`checks.shortfall_baseline_${what}`, values);
  return t(`checks.shortfall_recent_${what}`, { ...values, hours: String(Math.round(short.hours ?? 24)) });
}

export function counts(view: AlarmsView): { alarms: number; warnings: number } {
  const alarms = view.alarms.filter((a) => a.level === "alarm").length;
  return { alarms, warnings: view.alarms.length - alarms };
}

/** The summary's kind: alarms or warnings on; else a check point with a problem; else something
 * that cannot be checked now; else all is well — only when nothing is on, wrong or unknown. */
export type Summary = "alarm" | "warning" | "attention" | "unknown" | "well";

export function summaryOf(view: AlarmsView): Summary {
  const { alarms, warnings } = counts(view);
  if (alarms) return "alarm";
  if (warnings) return "warning";
  if (view.checks.some((c) => c.state === "problem")) return "attention";
  if (view.unknown.length || view.checks.some((c) => c.state === "unknown")) return "unknown";
  return "well";
}
