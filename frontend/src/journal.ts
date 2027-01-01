// What the Journal tab draws from the plugin's journal (vtherm_smart_boiler/journal): each entry's
// group, the spans the heat call, control and each alarm lasted, the water's steps and the time
// axis. The entries are the plugin's own; nothing is decided here.
import { nextMidnight } from "./time";
import { clock, dayLabel, tickStyle } from "./timeline";
import { differenceFromShown, differenceToShown, temperatureUnit, toShown } from "./units";

/** Where a time axis's label sits: the views' one rule (``timeline.tickStyle``). */
export { tickStyle };
import type { Why } from "./why";

/** A day as the axes name it: kept here for the views that read it from the journal. */
export { dayLabel };

export const HOUR_MS = 3600000;
export const DAY_MS = 24 * HOUR_MS;

export type Kind =
  | "started"
  | "stopped"
  | "call_on"
  | "call_off"
  // I23: heating held on through VT's activation delay, the plugin heating when VT began to wait.
  | "delay_hold"
  | "water"
  | "circuit_need"
  | "circuit_need_end"
  | "handed_back"
  // The stop's own hand-back not shown by the boiler's device before the stop: control let go,
  // the hand-back stays owed and the next start sends it again. Never said to be made.
  | "hand_back_unconfirmed"
  // I23.5: the stop of a settings save's reload kept the boiler instead of handing it back; the
  // next run takes it up (`took_over`), else the setpoint lapses by itself within a minute.
  | "kept_at_save"
  | "took_over"
  | "alarm_on"
  | "alarm_changed"
  | "alarm_off"
  | "settings"
  // I22: "Heat hot water now" asked, and how the request ended; a restart of the boiler's interface.
  | "hot_water_request"
  | "hot_water_request_end"
  | "interface_restart"
  // I26.2: the hold of VT's "off" moved — `value` the hold now, `previous` before, in seconds;
  // its rule (default, learned, minimum) as the one reason.
  | "vt_off_hold"
  // I28.5: a circuit behind a mixing valve the plugin runs — `subject` the circuit; its target
  // while control drives it, `value` now and `previous` the one before (°C); its valve closed for
  // safety, `cause` "too_hot" or "sensor_lost".
  | "mixing_target"
  | "mixing_closed"
  // W33: the outdoor cut-off began to hold central heating off, or ended — `value` the outdoor
  // temperature then and `threshold` its threshold (°C), the source of the value the one reason;
  // an end's `cause`: "below" or "no_live_reading".
  | "cutoff_start"
  | "cutoff_end"
  // W61: the plugin's limit of open valves began to hold wanted heat back, or let go — `cause`
  // "too_closed", "small_rooms" (W66, no figures) or "not_known", `value` the openings together and
  // `threshold` the sum needed (percent); an end's `duration`, seconds.
  | "valves_held"
  | "valves_held_end"
  // W9: a room's valve began to be held open for the boiler's pump, or is held no longer —
  // `subject` the room's thermostat, an end's `cause` why (`core/valve_hold.py`, `Cause`).
  | "valve_hold"
  | "valve_hold_end"
  // W32: a warmer water asked for once — the boiler's own lowest water found, `value` it and
  // `previous` what control asks for (°C); or the boiler did not follow, `value` what it showed
  // and `previous` the warmer water asked for.
  | "lowest_water_found"
  | "probe_not_followed"
  // W34: a measured building value reset, and the reset undone — `subject` the value
  // (`loss_coefficient` or `heating_threshold`), `value` what it was (none where it had none).
  | "building_reset"
  | "building_restored";

/** I22.19: one field a settings save changed — `<section>.<key>`, its value before and after (an
 * entity as its ID), its unit, and whether its values are withheld (the MQTT top topic and node:
 * only "changed" is told). */
export interface SettingChange {
  field: string;
  before: unknown;
  after: unknown;
  unit: string | null;
  redacted: boolean;
}

export interface JournalEntry {
  /** Seconds since the epoch, as the plugin keeps them. */
  at: number;
  kind: Kind;
  reasons?: string[];
  value?: number;
  previous?: number;
  /** W33: a cut-off entry's threshold, °C. W61: a limit of open valves entry's sum needed, percent. */
  threshold?: number;
  subject?: string;
  level?: string;
  /** W34: who reset or undid a measured building value — the Home Assistant user's name, which
   * the plugin gives to administrators only; absent for an automation and for anyone else. */
  user_name?: string;
  /** I16.2: an event's evidence, kept when it came on. */
  why?: Why;
  /** I20.5: a start's or a stop's cause; an alarm's end, why it ended; "still_on" for an alarm
   * still on after a start. Absent from entries kept before I20.5. I22: a hot-water request's
   * end, its outcome. */
  cause?: string;
  /** I20.5: an alarm's end, seconds since it came on. I22: a hot-water request's end, the seconds
   * from the press to the charge's start; a restart of the boiler's interface, the seconds until
   * control sent its commands again — `null` without one. */
  duration?: number | null;
  /** I20.5: an alarm still on after a start, when it came on (seconds since the epoch). I22: a
   * hot-water request's end, when it was asked. */
  since?: number;
  /** I20.5: an alarm changed, its level and its finding before. */
  was_level?: string;
  was_reason?: string;
  /** I22.19: a settings save, what it changed; absent from an entry kept before. Read through
   * `settingChanges`. */
  changes?: unknown;
}

export interface JournalAnswer {
  entries: JournalEntry[];
  days: number;
  max: number;
}

export type Group = "control" | "call" | "water" | "alarm" | "settings";
export const GROUPS: Group[] = ["control", "call", "water", "alarm", "settings"];

const GROUP_OF: Record<Kind, Group> = {
  started: "control",
  stopped: "control",
  took_over: "control",
  handed_back: "control",
  hand_back_unconfirmed: "control",
  kept_at_save: "control",
  call_on: "call",
  call_off: "call",
  delay_hold: "call",
  water: "water",
  circuit_need: "water",
  circuit_need_end: "water",
  alarm_on: "alarm",
  alarm_changed: "alarm",
  alarm_off: "alarm",
  settings: "settings",
  // I22: a hot-water request asks the boiler for heat, as VT's call does; a restart of the
  // boiler's interface is control's link to the boiler.
  hot_water_request: "call",
  hot_water_request_end: "call",
  interface_restart: "control",
  // I26.2: how long control holds VT's "off" — control's own value.
  vt_off_hold: "control",
  // I28.5: a mixed circuit's water, as the boiler's; its valve closed for safety, control's own
  // act (the alarm it raises is journaled as every alarm is).
  mixing_target: "water",
  mixing_closed: "control",
  // W33: the cut-off holds VT's call off from the boiler: told with the heat call.
  cutoff_start: "call",
  cutoff_end: "call",
  // W61: the limit of open valves holds VT's call off from the boiler, as the cut-off does.
  valves_held: "call",
  valves_held_end: "call",
  // W9: a room's valve held open and then closed by the plugin itself: its own act.
  valve_hold: "control",
  valve_hold_end: "control",
  // W32: the boiler's own water; a boiler that did not follow ends control's hold of it.
  lowest_water_found: "water",
  probe_not_followed: "control",
  // W34: a reset of a measured building value and its undo: a change made by hand, told with the
  // settings.
  building_reset: "settings",
  building_restored: "settings",
};

export function groupOf(entry: JournalEntry): Group {
  return GROUP_OF[entry.kind] ?? "control";
}

/** The fields whose values are never shown, whatever an entry holds: the MQTT top topic and
 * node (I22.19, the owner's decision 2a of 2026-12-08), as the diagnostics withhold them. */
const WITHHELD = new Set(["mqtt_top", "mqtt_node"]);

/** I22.19: what a settings entry says it changed, each change checked: one without a field name
 * is left out; a value withheld — or of a withheld field — is never kept; a unit only where it is
 * a text. `null` where the entry lists none (one kept before I22.19, or a list of another type). */
export function settingChanges(entry: JournalEntry): SettingChange[] | null {
  const raw = entry.changes;
  if (!Array.isArray(raw)) return null;
  return raw.flatMap((item): SettingChange[] => {
    if (typeof item !== "object" || item === null || Array.isArray(item)) return [];
    const change = item as Record<string, unknown>;
    const field = change.field;
    if (typeof field !== "string" || !field.trim()) return [];
    const redacted = change.redacted === true || WITHHELD.has(field.split(".").pop() ?? "");
    return [
      {
        field,
        before: redacted ? null : change.before,
        after: redacted ? null : change.after,
        unit: typeof change.unit === "string" && change.unit.trim() ? change.unit : null,
        redacted,
      },
    ];
  });
}

/** The plugin's own units measured in kelvin, as `units.py` `_IN_KELVIN` has them: how each is
 * written in Home Assistant's unit (`{u}`: °C or °F, never K) and the power of the kelvin in it —
 * 1 a difference, a ramp or degree-days, −1 per kelvin. */
const IN_KELVIN: Record<string, [form: string, power: 1 | -1]> = {
  K: ["{u}", 1],
  "K/min": ["{u}/min", 1],
  "K·d": ["{u}·d", 1],
  "kW/K": ["kW/{u}", -1],
  "/K·d": ["/{u}·d", -1],
  "/K": ["/{u}", -1],
};

/** O9: a changed setting's number as the plugin's settings show it in Home Assistant's unit (the
 * value is kept as stored, in °C or kelvin): a temperature (°C) as a temperature, a difference
 * (K) by its scale — shown as °C in °C, never K —, a ramp or degree-days likewise, a quantity per
 * kelvin by the inverse scale. In °F a temperature or a difference is told to one decimal, the
 * rest as they come; any other unit as it is. */
function shownChange(value: number, unit: string | null): { value: number; unit: string | null; digits: number } {
  const own = unit ?? "";
  const fahrenheit = temperatureUnit() === "°F";
  if (own === "°C") return { value: toShown(value), unit: temperatureUnit(), digits: fahrenheit ? 1 : 3 };
  const kelvin = IN_KELVIN[own];
  if (!kelvin) return { value, unit, digits: 3 };
  const [form, power] = kelvin;
  const scaled = power === 1 ? differenceToShown(value) : differenceFromShown(value);
  return { value: scaled, unit: form.replace("{u}", temperatureUnit()), digits: own === "K" && fahrenheit ? 1 : 3 };
}

/** How a changed value reads: "not set" for none, on or off for a yes or no, a number in the
 * user's language with its unit (a temperature or a quantity measured in kelvin in Home
 * Assistant's unit, `shownChange`), a text (an entity's ID) as it is, a list item by item;
 * anything else cut short. `words`: the page's texts and the user's language. */
export function changeValue(
  value: unknown,
  unit: string | null,
  words: { t: (key: string) => string; language: string },
): string {
  if (value == null || value === "") return words.t("journal.value_none");
  if (typeof value === "boolean") return words.t(value ? "journal.value_on" : "journal.value_off");
  if (typeof value === "number") {
    if (!Number.isFinite(value)) return "—";
    const shown = shownChange(value, unit);
    const number = new Intl.NumberFormat(words.language, { maximumFractionDigits: shown.digits }).format(shown.value);
    return shown.unit ? `${number} ${shown.unit}` : number;
  }
  if (typeof value === "string") return value;
  if (Array.isArray(value)) {
    return value.length ? value.map((item) => changeValue(item, null, words)).join(", ") : words.t("journal.value_none");
  }
  const text = JSON.stringify(value) ?? "—";
  return text.length > 80 ? `${text.slice(0, 79)}…` : text;
}

/** How a changed field's value reads: the limit of open valves' yes or no in its form's two words,
 * any other as `changeValue` says it. */
export function fieldValue(
  field: string,
  value: unknown,
  unit: string | null,
  words: { t: (key: string) => string; language: string },
): string {
  if (field === "control.valve_guard" && typeof value === "boolean") {
    return words.t(value ? "journal.value_valves_hold" : "journal.value_valves_alarm");
  }
  return changeValue(value, unit, words);
}

/** The option flow's steps, where a field's label is looked up by its key (`translations/*.json`,
 * `options.step.<step>.data.<key>`). */
export const OPTION_STEPS = [
  "connection",
  "mode",
  "room_limits",
  "interface",
  "heating",
  "hot_water",
  "faults",
  "gas_power",
  "wired_thermostat",
  "level",
  "circuit",
  "control",
  "control_entity",
  "control_curve",
  "control_behaviour",
  "control_alarms",
  "control_relay",
] as const;

/** A changed field's name: its section's — the journal's own text where it has one —, any part
 * between, and its key's label in the settings (`label(key)`, empty where none), else the key
 * itself, its underscores as spaces. */
export function fieldName(
  field: string,
  section: (key: string) => string | null,
  label: (key: string) => string,
): string {
  const parts = field.split(".").filter(Boolean);
  const key = parts.pop() ?? field;
  const own = label(key) || key.replace(/_/g, " ");
  const before = parts.map((part, i) => (i === 0 ? (section(part) ?? part) : part));
  return [...before, own].join(" · ");
}

/** A stretch of time, in milliseconds; `open` while it has not ended by `to`. */
export interface Span {
  start: number;
  end: number;
  open: boolean;
}

const ms = (entry: JournalEntry) => entry.at * 1000;

/** The spans between an entry that starts something and the one that ends it, within
 * [from, to]: one still running at `to` is open; one running at `from` starts there. The
 * plugin's stop ends whatever ran, since nothing is known of the time it did not run. */
export function spans(
  entries: JournalEntry[],
  from: number,
  to: number,
  starts: (e: JournalEntry) => boolean,
  ends: (e: JournalEntry) => boolean,
): Span[] {
  const out: Span[] = [];
  let begun: number | null = null;
  for (const entry of entries) {
    const at = ms(entry);
    if (at > to) break;
    if (begun == null && starts(entry)) begun = at;
    else if (begun != null && (ends(entry) || entry.kind === "stopped")) {
      if (at >= from) out.push({ start: Math.max(begun, from), end: at, open: false });
      begun = null;
    }
  }
  if (begun != null) out.push({ start: Math.max(begun, from), end: to, open: true });
  return out;
}

/** The heat call's spans. */
export function callSpans(entries: JournalEntry[], from: number, to: number): Span[] {
  return spans(entries, from, to, (e) => e.kind === "call_on", (e) => e.kind === "call_off");
}

/** The spans control held the boiler. */
export function controlSpans(entries: JournalEntry[], from: number, to: number): Span[] {
  return spans(entries, from, to, (e) => e.kind === "took_over", (e) => e.kind === "handed_back");
}

const ALARM_KINDS = new Set<Kind>(["alarm_on", "alarm_changed", "alarm_off"]);

/** Each alarm's spans, by its entity key, with the highest level it reached in each. I20.5:
 * the plugin's stop ends an alarm on (its own end comes first, or the stop where it does not),
 * and its "still on" start after the restart opens it again; a start that no stop came before
 * ends it too, since nothing is known of the time between. An end whose start is not in view —
 * an alarm on at a start before I20.5, which was not journaled — is drawn from when it came on
 * where it says how long it lasted, else from the plugin's start before it, else from the
 * window's start: never dropped. A change with no start in view opens it. */
export function alarmSpans(
  entries: JournalEntry[],
  from: number,
  to: number,
): { subject: string; level: string; span: Span }[] {
  const subjects = [
    ...new Set(entries.filter((e) => ALARM_KINDS.has(e.kind) && e.subject != null).map((e) => e.subject ?? "")),
  ];
  return subjects.flatMap((subject) => {
    const out: { subject: string; level: string; span: Span }[] = [];
    let begun: number | null = null;
    let level = "warning";
    let started: number | null = null; // the plugin's last start
    const end = (at: number) => {
      if (begun != null && at >= from) out.push({ subject, level, span: { start: Math.max(begun, from), end: at, open: false } });
      begun = null;
    };
    for (const entry of entries) {
      const at = ms(entry);
      if (at > to) break;
      const mine = entry.subject === subject;
      if (entry.kind === "stopped" || entry.kind === "started") {
        end(at);
        if (entry.kind === "started") started = at;
      } else if (mine && (entry.kind === "alarm_on" || entry.kind === "alarm_changed")) {
        if (begun == null) {
          begun = at;
          level = entry.level ?? "alarm";
        } else if (entry.level !== "warning") level = "alarm";
      } else if (mine && entry.kind === "alarm_off") {
        if (begun == null) {
          begun = typeof entry.duration === "number" ? at - entry.duration * 1000 : (started ?? from);
          level = entry.level ?? "warning";
        }
        end(at);
      }
    }
    if (begun != null) out.push({ subject, level, span: { start: Math.max(begun, from), end: to, open: true } });
    return out;
  });
}

/** The water's steps within [from, to] as [time, °C | null]: each value held until the next,
 * a gap (null) where control let go or the plugin stopped. */
export function waterSteps(entries: JournalEntry[], from: number, to: number): [number, number | null][] {
  const out: [number, number | null][] = [];
  let current: number | null = null;
  for (const entry of entries) {
    const at = ms(entry);
    if (at > to) break;
    let next: number | null = current;
    if (entry.kind === "water" && typeof entry.value === "number") next = entry.value;
    else if (entry.kind === "handed_back" || entry.kind === "stopped" || entry.kind === "started") next = null;
    else continue;
    if (at < from) {
      current = next;
      continue;
    }
    if (!out.length) out.push([from, current]);
    out.push([at, next]);
    current = next;
  }
  if (!out.length) out.push([from, current]);
  out.push([to, current]);
  return out;
}

/** The entries within [from, to] of the groups shown, newest first. */
export function shownEntries(entries: JournalEntry[], from: number, to: number, groups: Set<Group>): JournalEntry[] {
  return entries.filter((e) => ms(e) >= from && ms(e) <= to && groups.has(groupOf(e))).reverse();
}

/** The time axis: every few hours within a day or so, else each day at midnight. */
export function timeTicks(
  from: number,
  to: number,
  language: string,
  narrow = false,
  timeZone?: string,
): { t: number; label: string }[] {
  const span = to - from;
  if (span <= 36 * HOUR_MS) {
    const step = (span <= 12 * HOUR_MS ? 2 : narrow ? 6 : 3) * HOUR_MS;
    const out: { t: number; label: string }[] = [];
    for (let t = Math.ceil(from / step) * step; t <= to; t += step) out.push({ t, label: clock(t, language, timeZone) });
    return out;
  }
  const days = span / DAY_MS;
  const every = days > 8 ? (narrow ? 4 : 2) : narrow && days > 4 ? 2 : 1;
  const out: { t: number; label: string }[] = [];
  let k = 0;
  for (let t = nextMidnight(from, timeZone); t <= to; t = nextMidnight(t, timeZone), k++) {
    if (k % every) continue;
    out.push({ t, label: dayLabel(t, language, timeZone) });
  }
  return out;
}

/** The range of the water's values, rounded out to 5 K, at least 10 K wide. */
export function waterRange(steps: [number, number | null][]): [number, number] {
  const values = steps.flatMap(([, v]) => (v == null ? [] : [v]));
  if (!values.length) return [20, 60];
  let low = Math.floor((Math.min(...values) - 1) / 5) * 5;
  let high = Math.ceil((Math.max(...values) + 1) / 5) * 5;
  if (high - low < 10) high = low + 10;
  return [low, high];
}
