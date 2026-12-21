// The why of an event (docs/en/development/plans/plan-i16-long-burn.md, I16.2): the evidence the plugin
// kept with a journal entry when the event came on — its facts, a row per room and, for frequent
// starts (I16.4), a row per start — worded for the Journal tab: temperatures and differences in
// Home Assistant's unit, durations in hours and minutes, moments with their date by the profile's
// clock, counts, powers in W or kW, codes in plain words. The evidence is the plugin's own;
// nothing is decided here. Pure.
import { formatDifference, formatNumber, formatTemperature } from "./format";
import { DAY_MS, dayLabel, type JournalEntry } from "./journal";
import { uses12Hours } from "./time";
import { clock } from "./timeline";

export type WhyUnit =
  | "temperature"
  | "difference"
  | "duration"
  | "percent"
  | "moment"
  | "code"
  | "rows"
  | "count"
  | "power";
/** One fact as the plugin keeps it: its key, its value, its unit. */
export type WhyFact = [string, number | string | string[] | null, WhyUnit];

export interface WhyRow {
  /** The room's zone; a start's moment (I16.4). */
  key: string;
  /** The room's name as the user knows it. */
  label?: string;
  facts: WhyFact[];
}

export interface Why {
  facts: WhyFact[];
  rows: WhyRow[];
  /** The rooms left out past the record's bound. */
  cut?: number;
  /** I16.4: frequent starts' starts, each with its moment (`at`) and its trigger. */
  starts?: WhyRow[];
  /** The earlier starts left out past the record's bound. */
  starts_cut?: number;
}

export interface WhyWords {
  language: string;
  timeZone?: string;
  /** A page text by its key; the key itself where there is none. */
  t: (key: string, values?: Record<string, string>) => string;
}

/** The text of `key` where the page has one, else `null`. */
function known(words: WhyWords, key: string, values?: Record<string, string>): string | null {
  const text = words.t(key, values);
  return text === key ? null : text;
}

/** A fact's name: a difference below zero by its other wording where there is one ("under its
 * setpoint" read as "over it"). */
export function factLabel(fact: WhyFact, words: WhyWords): string {
  const [key, value, unit] = fact;
  if (unit === "difference" && typeof value === "number" && value < 0) {
    const other = known(words, `why.${key}_negative`);
    if (other) return other;
  }
  return known(words, `why.${key}`) ?? key;
}

/** A duration in hours and minutes; days and hours past two days; seconds under a minute (VT's
 * minimal activation, its activation delay — I16.4). */
export function formatDuration(seconds: number, words: WhyWords): string {
  if (seconds < 60) return words.t("why.duration_s", { s: String(Math.round(seconds)) });
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return words.t("why.duration_min", { m: String(minutes) });
  const hours = Math.floor(minutes / 60);
  if (hours >= 48) {
    return words.t("why.duration_d_h", { d: String(Math.floor(hours / 24)), h: String(hours % 24) });
  }
  const rest = minutes % 60;
  return rest
    ? words.t("why.duration_h_min", { h: String(hours), m: String(rest) })
    : words.t("why.duration_h", { h: String(hours) });
}

/** A moment with its date, in the user's language — "1 gru, 04:22", "Dec 1, 04:22 AM". */
export function momentLabel(t: number, language: string, timeZone?: string): string {
  try {
    return new Intl.DateTimeFormat(language, {
      day: "numeric",
      month: "short",
      hour: uses12Hours(language) ? "numeric" : "2-digit",
      minute: "2-digit",
      timeZone,
    }).format(t);
  } catch {
    return `${dayLabel(t, language, timeZone)} ${clock(t, language, timeZone)}`;
  }
}

/** A power in watts: W below 1 kW, kW with a decimal from it. */
export function formatPower(watts: number, language: string): string {
  return watts < 1000 ? `${formatNumber(watts, language, 0)} W` : `${formatNumber(watts / 1000, language, 1)} kW`;
}

/** A fact's value in words; "—" where it is not known. `rows` names the rooms a fact names. */
export function factValue(fact: WhyFact, words: WhyWords, rows: WhyRow[] = []): string {
  const [key, value, unit] = fact;
  if (value == null) return "—";
  const lang = words.language;
  switch (unit) {
    case "temperature":
      return typeof value === "number" ? formatTemperature(value, lang) : "—";
    case "difference": {
      if (typeof value !== "number") return "—";
      const shown = value < 0 && known(words, `why.${key}_negative`) ? -value : value;
      return formatDifference(shown, lang);
    }
    case "duration":
      return typeof value === "number" ? formatDuration(value, words) : "—";
    case "percent":
      return typeof value === "number" ? `${formatNumber(value, lang, 0)} %` : "—";
    case "moment":
      return typeof value === "number" ? momentLabel(value * 1000, lang, words.timeZone) : "—";
    case "count":
      return typeof value === "number" ? formatNumber(value, lang, 0) : "—";
    case "power":
      return typeof value === "number" ? formatPower(value, lang) : "—";
    case "code":
      return typeof value === "string" ? (known(words, `why.${key}_${value}`) ?? value) : "—";
    case "rows": {
      const names = new Map(rows.map((row) => [row.key, row.label || row.key]));
      return Array.isArray(value) ? value.map((zone) => names.get(zone) ?? zone).join(", ") : "—";
    }
    default:
      return String(value);
  }
}

/** The facts told first, and the rule's own numbers (keys "rule_…") apart. */
export function splitFacts(why: Why): { told: WhyFact[]; rule: WhyFact[] } {
  const rule = why.facts.filter(([key]) => key.startsWith("rule_"));
  return { told: why.facts.filter(([key]) => !key.startsWith("rule_")), rule };
}

/** The rooms' columns: every fact key the rows carry, in the order they first come. */
export function whyColumns(why: Why): string[] {
  const columns: string[] = [];
  for (const row of why.rows) for (const [key] of row.facts) if (!columns.includes(key)) columns.push(key);
  return columns;
}

/** I16.4: the starts' columns — every fact key the starts carry but their moment, which heads
 * each row. */
export function startColumns(why: Why): string[] {
  return whyColumns({ facts: [], rows: why.starts ?? [] }).filter((key) => key !== "at");
}

/** A start's time of day, heading its row; its key where it has no moment. */
export function startTime(row: WhyRow, words: WhyWords): string {
  const at = rowFact(row, "at")?.[1];
  return typeof at === "number" ? clock(at * 1000, words.language, words.timeZone) : row.key;
}

/** A row's fact by its key. */
export function rowFact(row: WhyRow, key: string): WhyFact | undefined {
  return row.facts.find(([k]) => k === key);
}

/** How a room stood when it was left out of the judgement (core/long_run.py, `RoomStatus`). */
const LEFT_OUT = new Set(["window", "window_pausing", "window_hold", "window_hold_pausing", "raised", "not_trusted"]);

/** Whether the room was left out of the judgement: drawn muted. */
export function leftOut(row: WhyRow): boolean {
  const status = rowFact(row, "status")?.[1];
  return typeof status === "string" && LEFT_OUT.has(status);
}

/** Whether an entry's moment lies within the last 24 h the overview's chart shows. */
export function onChart(entry: JournalEntry, now: number): boolean {
  const t = entry.at * 1000;
  return t <= now && now - t <= DAY_MS;
}

/** An entry's own key, for what the tab keeps unfolded. */
export function entryKey(entry: JournalEntry): string {
  return `${entry.at}|${entry.kind}|${entry.subject ?? ""}|${(entry.reasons ?? []).join(",")}`;
}
