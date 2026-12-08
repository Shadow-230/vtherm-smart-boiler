// The boiler's alarms and warnings as the plugin answers them for the VTherm Dashboard's Overview
// (docs/en/development/plans/plan-vtherm-dashboard.md, VD3; `vtherm_smart_boiler/alarms`): the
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

export interface AlarmsView {
  alarms: AlarmNow[];
  /** The alarms that cannot be judged now, by key. */
  unknown: string[];
  checks: CheckPoint[];
}

/** The plugin's answer, with every part the widgets read; any other is incomplete. */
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
  return { alarms, unknown, checks };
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
