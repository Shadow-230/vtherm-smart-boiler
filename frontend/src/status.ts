// What the Status and alarms tab shows, read from the plugin's own entities: the boiler
// diagnosis's reasons in order and what each means, the alarms with the active ones first, the
// signals' health and the building values with where they come from. Nothing is judged here:
// the plugin's entities say it all; the page only puts their figures into words.
import { shortfallOf, type Shortfall } from "./alarms";
import { drawable } from "./curve";
import { numberOf } from "./format";
import type { HassEntity } from "./types";
import { attributeCelsius, differenceFromShown } from "./units";

/** The plugin's own texts, from its translations (`translations/*.json`), loaded by Home
 * Assistant in the user's language. */
export type Localize = (key: string) => string;

export const DOMAIN = "vtherm_smart_boiler";

/** The text of an entity's name, state or attribute state from the plugin's translations;
 * `fallback` where the translations do not have it. */
export function entityText(
  localize: Localize | null,
  platform: "sensor" | "binary_sensor" | "button",
  key: string,
  path: string,
  fallback: string,
): string {
  const text = localize?.(`component.${DOMAIN}.entity.${platform}.${key}.${path}`);
  return text || fallback;
}

// ------------------------------------------------------------------------- the boiler diagnosis

export type ReasonKind = "problem" | "info" | "missing" | "data" | "fine";

export interface ReasonInfo {
  code: string;
  kind: ReasonKind;
  value: number | null;
  limit: number | null;
  /** For a value between two limits, the upper one (the lower one is `limit`). */
  upper?: number;
  detail?: string;
  /** I13.5: beside the start loss, the share of burns under 3 minutes (0–1). */
  very_short_share?: number;
  /** Beside the start loss, the share of burns under 10 minutes (0–1). */
  short_share?: number;
  /** Beside the condensing share, the mean return during heating burns, in the system's unit. */
  mean_return?: number;
  /** Beside the condensing share, the return below which the boiler condenses, in the system's
   * unit. */
  condensing_return?: number;
  /** Beside the load, the boiler's lowest output against the house's design load (0–1). */
  min_to_design?: number;
  /** Beside the load, the outdoor temperature above which the house needs less than the
   * boiler's lowest output, in the system's unit. */
  crossover?: number;
  /** Beside the load, the boiler's lowest output (kW). */
  min_power_kw?: number;
  /** Beside the load, the heating burn time a start, on average (minutes). */
  mean_burn_min?: number;
  /** I20.2: beside the load, the days its share is taken over (the season kept) and the days the
   * mean burn covers (the diagnosis's window). */
  season_days?: number;
  window_days?: number;
  /** I22.12: beside the mean return, the days that kept it. */
  mean_return_days?: number;
  /** I16.4: beside the starts, the window's starts by trigger; I22.12: over `triggers_days`, the
   * days that kept the split. */
  triggers?: StartSplit;
  triggers_days?: number;
  /** ... and, where frequent or in between, their likely cause (`core/starts.py`'s `Cause`). */
  cause?: string;
}

/** The starts of a window by trigger (`core/starts.py`'s `StartSplit`): VT's call, the burner's
 * own restart, right after hot water, right after a restart of the boiler's interface (I22.19;
 * 0 where an older plugin does not count it), not told; and the short calls from one or two
 * rooms. W61: right after the plugin's own limit of open valves let go of wanted heat (`hold`; 0
 * where an older plugin does not count it). W4: right after the least pause ended (`pause`; 0
 * where an older plugin does not count it, and absent where a split is put together by hand). */
export interface StartSplit {
  call: number;
  restart: number;
  hot_water: number;
  interface_restart: number;
  hold: number;
  pause?: number;
  unknown: number;
  short_calls: number;
}

/** A count: a finite number, 0 or more. */
const isCount = (value: unknown): value is number => typeof value === "number" && Number.isFinite(value) && value >= 0;

function startSplit(raw: unknown): StartSplit | null {
  if (typeof raw !== "object" || raw === null) return null;
  const r = raw as Record<string, unknown>;
  const keys = ["call", "restart", "hot_water", "unknown", "short_calls"] as const;
  if (!keys.every((key) => isCount(r[key]))) return null;
  const split = Object.fromEntries(keys.map((key) => [key, r[key]])) as unknown as StartSplit;
  return {
    ...split,
    interface_restart: isCount(r.interface_restart) ? r.interface_restart : 0,
    hold: isCount(r.hold) ? r.hold : 0,
    pause: isCount(r.pause) ? r.pause : 0,
  };
}

const KIND_ORDER: ReasonKind[] = ["problem", "info", "missing", "data", "fine"];
const FIGURES = [
  "upper",
  "very_short_share",
  "short_share",
  "mean_return",
  "condensing_return",
  "min_to_design",
  "crossover",
  "min_power_kw",
  "mean_burn_min",
  "season_days",
  "window_days",
  "mean_return_days",
  "triggers_days",
] as const;

/** How a reason's value and limits read: days, a count, starts per hour, a share (0–1) shown as
 * a percentage, or the fuel lost to starts (0–1) as a percentage with a decimal — the codes of
 * `core/diagnosis.py`. */
export const REASON_UNITS: Record<string, "days" | "count" | "per_hour" | "share" | "loss"> = {
  monitored_days: "days",
  heating_burns: "count",
  checks_made: "count",
  frequent_starts: "per_hour",
  some_starts: "per_hour",
  few_starts: "per_hour",
  start_loss_high: "loss",
  start_loss_low: "loss",
  low_condensing: "share",
  some_condensing: "share",
  good_condensing: "share",
  load_often_below_min_power: "share",
  load_below_min_fast_cycles: "share",
  load_below_min_large_boiler: "share",
  load_below_min_room_control: "share",
  load_below_min_warm_water: "share",
  load_below_min_cold_water: "share",
  load_below_min_warm_water_main_curve: "share",
  load_below_min_cold_water_main_curve: "share",
  load_below_min_cause_unknown: "share",
  load_sometimes_below_min_power: "share",
  load_rarely_below_min_power: "share",
};

/** The diagnosis's reasons from its sensor's attributes, problems first, then information, what
 * could not be checked, what data is missing, and what is fine — each kind in the plugin's own
 * order — each with the figures beside it that its sensor gives. */
export function diagnosisReasons(entity: HassEntity | undefined): ReasonInfo[] {
  const reasons = entity?.attributes.reasons;
  if (!Array.isArray(reasons)) return [];
  const read = reasons.flatMap((reason): ReasonInfo[] => {
    if (typeof reason !== "object" || reason === null) return [];
    const r = reason as Record<string, unknown>;
    if (typeof r.code !== "string" || !KIND_ORDER.includes(r.kind as ReasonKind)) return [];
    const triggers = startSplit(r.triggers);
    return [
      {
        code: r.code,
        kind: r.kind as ReasonKind,
        value: typeof r.value === "number" ? r.value : null,
        limit: typeof r.limit === "number" ? r.limit : null,
        ...(typeof r.detail === "string" ? { detail: r.detail } : {}),
        ...Object.fromEntries(FIGURES.flatMap((key) => (typeof r[key] === "number" ? [[key, r[key]]] : []))),
        ...(triggers ? { triggers } : {}),
        ...(typeof r.cause === "string" ? { cause: r.cause } : {}),
      },
    ];
  });
  return KIND_ORDER.flatMap((kind) => read.filter((r) => r.kind === kind));
}

/** What the diagnosis rests on: whether it is provisional — on fewer than 21 days with heating,
 * or less than 60 % of its reference season seen — its days with heating, the share of the
 * season not seen yet (0–1) and which season that is, the days under control it covers (I15.3),
 * and whether the hot-water split of the burns is a guess; `null` where its sensor says none of
 * it. I22.10: why it is provisional (`provisionalCause`: days read back without their outdoor
 * bands, the season not seen enough, too few days; `null` where the sensor does not say, as an
 * older plugin) and how the starts are taken (`startsMethod`: weighted to the season, or plain);
 * I22.14: the days kept from before monitoring began, read back from Home Assistant's history. */
export interface DiagnosisBasis {
  provisional: boolean;
  heatingDays: number | null;
  unseen: number | null;
  reference: string | null;
  underControl: number | null;
  splitGuessed: boolean;
  provisionalCause: ProvisionalCause | null;
  startsMethod: StartsMethod | null;
  daysReadBack: number | null;
}

export type ProvisionalCause = "days_without_bands" | "season_not_seen" | "too_few_days";
export type StartsMethod = "plain" | "season";
const PROVISIONAL_CAUSES: readonly string[] = ["days_without_bands", "season_not_seen", "too_few_days"];
const STARTS_METHODS: readonly string[] = ["plain", "season"];

/** One of `known`'s codes; else `null` — a code of another type, or one the page does not know. */
function codeIn<T extends string>(value: unknown, known: readonly string[]): T | null {
  return typeof value === "string" && known.includes(value) ? (value as T) : null;
}

export function diagnosisBasis(entity: HassEntity | undefined): DiagnosisBasis | null {
  const attributes = entity?.attributes;
  if (!attributes) return null;
  const readBack = attributes.days_read_back;
  const found: DiagnosisBasis = {
    provisional: attributes.provisional === true,
    heatingDays: numberAttribute(attributes.heating_days),
    unseen: numberAttribute(attributes.season_unseen),
    reference: typeof attributes.season_reference === "string" ? attributes.season_reference : null,
    underControl: numberAttribute(attributes.days_under_control),
    splitGuessed: attributes.burn_split_guessed === true,
    provisionalCause: codeIn<ProvisionalCause>(attributes.provisional_cause, PROVISIONAL_CAUSES),
    startsMethod: codeIn<StartsMethod>(attributes.starts_method, STARTS_METHODS),
    daysReadBack: isCount(readBack) ? Math.round(readBack) : null,
  };
  const known = found.heatingDays != null || found.unseen != null || found.underControl != null;
  return found.provisional || found.splitGuessed || known ? found : null;
}

/** I22.14: the days the diagnosis keeps from before monitoring began, read back from Home
 * Assistant's history — a whole number above 0; else `null` (none, or not said). Read apart
 * from the basis, as the header names it beside "monitoring since" whatever else is known. */
export function daysReadBack(entity: HassEntity | undefined): number | null {
  const value = entity?.attributes.days_read_back;
  return isCount(value) && Math.round(value) > 0 ? Math.round(value) : null;
}

/** I22.12: the diagnosis's window in days, as a reason over it names its span: its own
 * `window_days`, else another reason's — every `window_days` is that window (I20.2); `null` where
 * none says. */
export function windowDays(reason: ReasonInfo, reasons: ReasonInfo[]): number | null {
  if (reason.window_days != null) return reason.window_days;
  return reasons.find((other) => other.window_days != null)?.window_days ?? null;
}

/** The reasons whose figure covers the diagnosis's window (I22.12): the starts, the start loss
 * and the condensing. */
const WINDOW_CODES = new Set([
  "frequent_starts",
  "some_starts",
  "few_starts",
  "start_loss_high",
  "start_loss_low",
  "low_condensing",
  "some_condensing",
  "good_condensing",
]);
const STARTS_CODES = new Set(["frequent_starts", "some_starts", "few_starts"]);

/** What a reason's words need besides its own figures (I22.10, I22.12): the diagnosis's window
 * (days), how its starts are taken, and the starts an hour of heating in the last 24 h (the
 * Burner tab's tile); each `null` where not known. */
export interface ReasonContext {
  window: number | null;
  method: StartsMethod | null;
  day: number | null;
}

export const NO_CONTEXT: ReasonContext = { window: null, method: null, day: null };

/** I13.4: the boiler's lowest and highest output against the house's design load, as the
 * diagnosis's sensor gives them, with the share of the design load from which the lowest output
 * is too large and whether it is; `null` where it gives none. */
export interface Sizing {
  minPower: number | null;
  maxPower: number | null;
  designLoad: number | null;
  designOutdoor: number | null;
  /** The lowest output against the design load (0–1). */
  minToDesign: number | null;
  /** The lowest output's share of the design load from which the boiler is too large (0–1). */
  largeFrom: number | null;
  tooLarge: boolean | null;
}

export function diagnosisSizing(entity: HassEntity | undefined): Sizing | null {
  const sizing = entity?.attributes.sizing;
  if (typeof sizing !== "object" || sizing === null) return null;
  const s = sizing as Record<string, unknown>;
  const found: Sizing = {
    minPower: numberAttribute(s.min_power_kw),
    maxPower: numberAttribute(s.max_power_kw),
    designLoad: numberAttribute(s.design_load_kw),
    designOutdoor: numberAttribute(s.design_outdoor),
    minToDesign: numberAttribute(s.min_to_design),
    largeFrom: numberAttribute(s.large_from),
    tooLarge: typeof s.too_large === "boolean" ? s.too_large : null,
  };
  return found.minPower == null && found.maxPower == null && found.designLoad == null ? null : found;
}

/** How the page writes a reason's figures: its texts with values put in, a number in the
 * user's language, and a temperature attribute (in Home Assistant's unit) as the page shows
 * it. */
export interface ReasonFormat {
  t: (key: string, values?: Record<string, string>) => string;
  number: (value: number, digits: number) => string;
  temperature: (value: number) => string;
}

const NONE = "—";

/** I15.3: what a reason's figure means, in plain words, with its numbers filled in — the
 * page's `checks.why_<code>` text; a load reason first says above which outdoor temperature the
 * house needs less than the boiler's smallest flame, and for how much of the heating time over
 * the season kept — then, I20.2, what the last days' breaks say, the mean burn over its own
 * days. A figure the sensor does not give reads "—". I22.12: a figure over the diagnosis's window
 * — the starts, the start loss, the condensing — names it (`{span}`, empty where the window is not
 * known); I22.10: the starts then say how they are taken, weighted to the season or plain — never
 * "weighted" where the sensor does not say. */
export function reasonSentence(
  reason: ReasonInfo,
  sizing: Sizing | null,
  f: ReasonFormat,
  context: ReasonContext = NO_CONTEXT,
): string {
  const unit = REASON_UNITS[reason.code];
  const percent = (v: number | null | undefined) => (v == null ? NONE : `${f.number(v * 100, 0)} %`);
  const shown = (v: number | null | undefined): string => {
    if (v == null) return NONE;
    if (unit === "share") return percent(v);
    if (unit === "loss") return `${f.number(v * 100, 1)} %`;
    if (unit === "per_hour" || unit === "days") return f.number(v, 1);
    return f.number(v, 0);
  };
  const overWindow = WINDOW_CODES.has(reason.code) && context.window != null;
  const values: Record<string, string> = {
    value: shown(reason.value),
    limit: shown(reason.limit),
    upper: shown(reason.upper),
    line: reason.condensing_return == null ? NONE : f.temperature(reason.condensing_return),
    crossover: reason.crossover == null ? NONE : f.temperature(reason.crossover),
    power: reason.min_power_kw == null ? NONE : `${f.number(reason.min_power_kw, 1)} kW`,
    burn: reason.mean_burn_min == null ? NONE : `${f.number(reason.mean_burn_min, 0)} min`,
    season: reason.season_days == null ? NONE : f.number(reason.season_days, 0),
    window: reason.window_days == null ? NONE : f.number(reason.window_days, 0),
    ratio: percent(reason.min_to_design),
    outdoor: sizing?.designOutdoor == null ? NONE : f.temperature(sizing.designOutdoor),
    large: percent(sizing?.largeFrom),
    span: overWindow ? f.t("checks.span_window", { days: f.number(context.window as number, 0) }) : "",
  };
  const own = f.t(`checks.why_${reason.code}`, values);
  const judged = reason.code.startsWith("load_") && reason.code !== "load_unknown";
  if (judged) return `${f.t("checks.why_load_rounds", values)} ${own}`;
  if (STARTS_CODES.has(reason.code) && context.method) return `${own} ${f.t(`checks.method_${context.method}`)}`;
  return own;
}

/** The figures shown beside a reason's sentence: the shares of burns under 10 and 3 minutes
 * beside the start loss (I13.5), the mean return beside the condensing share; I16.4: the starts
 * by trigger beside the starts — I22.19: a restart of the boiler's interface among them where
 * one was counted. I22.10: beside the starts, those of the last 24 h too; I22.12: the mean return
 * and the starts by trigger each over their own days, where the sensor says them. */
export function reasonFigures(reason: ReasonInfo, f: ReasonFormat, context: ReasonContext = NO_CONTEXT): string[] {
  const percent = (v: number) => `${f.number(v * 100, 0)} %`;
  const days = (value: number | undefined) => (value == null ? null : f.number(value, 0));
  const figures: string[] = [];
  if (STARTS_CODES.has(reason.code) && context.day != null)
    figures.push(f.t("checks.last_24h", { value: f.number(context.day, 1) }));
  if (reason.short_share != null) figures.push(f.t("checks.under_10_min", { value: percent(reason.short_share) }));
  if (reason.very_short_share != null)
    figures.push(f.t("checks.under_3_min", { value: percent(reason.very_short_share) }));
  if (reason.mean_return != null) {
    const value = f.temperature(reason.mean_return);
    const over = days(reason.mean_return_days);
    figures.push(over == null ? f.t("checks.mean_return", { value }) : f.t("checks.mean_return_days", { value, days: over }));
  }
  const split = reason.triggers;
  // A split put together by hand, or by a page before W61, may lack `hold`: none counted.
  const hold = split && isCount(split.hold) ? split.hold : 0;
  // W4: likewise for `pause`.
  const pause = split && isCount(split.pause) ? split.pause : 0;
  if (split && split.call + split.restart + split.hot_water + split.interface_restart + hold + pause + split.unknown > 0) {
    const count = (v: number) => f.number(v, 0);
    const values = {
      call: count(split.call),
      restart: count(split.restart),
      hot_water: count(split.hot_water),
      interface: count(split.interface_restart),
      hold: count(hold),
      pause: count(pause),
      unknown: count(split.unknown),
    };
    // W61, W4: each of the three later triggers is named only where one was counted.
    const key =
      "checks.by_trigger" +
      `${split.interface_restart > 0 ? "_interface" : ""}${hold > 0 ? "_hold" : ""}${pause > 0 ? "_pause" : ""}`;
    const text = f.t(key, values);
    const over = days(reason.triggers_days);
    figures.push(over == null ? text : f.t("checks.by_trigger_days", { days: over, split: text }));
  }
  return figures;
}

/** I16.4: the starts' likely cause and what to look at, in plain words; "" where none is named. */
export function reasonCause(reason: ReasonInfo, f: ReasonFormat): string {
  if (!reason.cause) return "";
  return f.t("checks.cause", {
    cause: f.t(`why.finding_${reason.cause}`),
    advice: f.t(`why.advice_${reason.cause}`),
  });
}

// -------------------------------------------------------------------- the breaks by outdoor band

/** I20.2: one outdoor band of the burner's breaks (`core/breaks.py`): its ends in the system's
 * unit (`null`: the row of no outdoor), the flame's hours on in it, its breaks by cause — the
 * boiler out under a call split by the rooms then: a room short, or the rooms at their setpoint —
 * and whether it holds the crossover. I22.19: a break across a restart of the boiler's interface
 * (`interfaceRestart`) apart from one across a restart of Home Assistant (`restart`); 0 where an
 * older plugin does not count it. */
export interface BreakRow {
  low: number | null;
  high: number | null;
  burnHours: number;
  rest: number;
  cyclingRoomsShort: number;
  cyclingAtSetpoint: number;
  shortGap: number;
  hotWater: number;
  restart: number;
  interfaceRestart: number;
  unknown: number;
  crossover: boolean;
}

/** The breaks of the history kept by outdoor band, over `days`, with the crossover (system's
 * unit) and the restarts — Home Assistant's, the boiler interface's — and breaks not told, all
 * bands together. */
export interface BreakTable {
  days: number | null;
  crossover: number | null;
  rows: BreakRow[];
  restart: number;
  interfaceRestart: number;
  unknown: number;
}

const COUNTS = [
  "rest",
  "cycling_rooms_short",
  "cycling_at_setpoint",
  "short_gap",
  "hot_water",
  "restart",
  "unknown",
] as const;

function breakRow(raw: unknown): BreakRow[] {
  if (typeof raw !== "object" || raw === null) return [];
  const r = raw as Record<string, unknown>;
  if (!isCount(r.burn_h) || !COUNTS.every((key) => isCount(r[key]))) return [];
  const count = (key: (typeof COUNTS)[number]) => r[key] as number;
  return [
    {
      low: numberAttribute(r.low),
      high: numberAttribute(r.high),
      burnHours: r.burn_h,
      rest: count("rest"),
      cyclingRoomsShort: count("cycling_rooms_short"),
      cyclingAtSetpoint: count("cycling_at_setpoint"),
      shortGap: count("short_gap"),
      hotWater: count("hot_water"),
      restart: count("restart"),
      interfaceRestart: isCount(r.interface_restart) ? r.interface_restart : 0,
      unknown: count("unknown"),
      crossover: r.crossover === true,
    },
  ];
}

/** I20.2: the diagnosis's breaks by outdoor band, as its sensor gives them; `null` where it gives
 * none, or where no band holds a break or an hour of burning. */
export function diagnosisBreaks(entity: HassEntity | undefined): BreakTable | null {
  const raw = entity?.attributes.breaks;
  if (typeof raw !== "object" || raw === null) return null;
  const b = raw as Record<string, unknown>;
  const rows = Array.isArray(b.bands) ? b.bands.flatMap(breakRow) : [];
  const counted = (row: BreakRow) =>
    row.burnHours +
    row.rest +
    row.cyclingRoomsShort +
    row.cyclingAtSetpoint +
    row.shortGap +
    row.hotWater +
    row.restart +
    row.interfaceRestart +
    row.unknown;
  if (!rows.some((row) => counted(row) > 0)) return null;
  const span = numberAttribute(b.span_h);
  return {
    days: span == null || !(span >= 0) ? null : span / 24,
    crossover: numberAttribute(b.crossover),
    rows,
    restart: rows.reduce((sum, row) => sum + row.restart, 0),
    interfaceRestart: rows.reduce((sum, row) => sum + row.interfaceRestart, 0),
    unknown: rows.reduce((sum, row) => sum + row.unknown, 0),
  };
}

/** The breaks no column of the table shows, all bands together, in words: those not told, those
 * across a restart of Home Assistant, those across a restart of the boiler's interface — each only
 * where there is one. */
export function breaksOther(table: BreakTable, f: ReasonFormat): string {
  const count = (value: number) => f.number(value, 0);
  return [
    table.unknown ? f.t("checks.breaks_not_told", { count: count(table.unknown) }) : "",
    table.restart ? f.t("checks.breaks_restart", { count: count(table.restart) }) : "",
    table.interfaceRestart ? f.t("checks.breaks_interface_restart", { count: count(table.interfaceRestart) }) : "",
  ]
    .filter(Boolean)
    .join(" · ");
}

/** A band's name: "-5 °C to 0 °C", or "not known" for the row of no outdoor. */
export function breakBand(row: BreakRow, f: ReasonFormat): string {
  if (row.low == null || row.high == null) return f.t("checks.breaks_no_outdoor");
  return f.t("checks.breaks_range", { low: f.temperature(row.low), high: f.temperature(row.high) });
}

// ----------------------------------------------------------------------------------- the alarms

/** The entities that report a problem besides the `alarm_*` ones; "Signals" is on while the
 * boiler link is fine, the others are on while there is a problem. */
const OTHER_ALARMS = ["connection", "long_burn", "outdoor_sensor_problem"] as const;

/** The alarms whose entity says why it is on in its `status`: what the outdoor sensor's check
 * found; W32: why the circuit the boiler mixes itself was given back. */
export const SAYS_STATUS: ReadonlySet<string> = new Set(["outdoor_sensor_problem", "alarm_second_circuit_lost"]);

/** W32: what "circuit's water too hot" found is no code but the names of its circuits: told as
 * such; `null` for any other alarm, and for a finding that is no text. */
export function circuitsFound(localize: Localize | null, key: string, finding: unknown): string | null {
  if (key !== "alarm_circuit_too_hot" || typeof finding !== "string") return null;
  const label = entityText(localize, "binary_sensor", key, "state_attributes.circuits.name", "");
  return label ? `${label}: ${finding}` : finding;
}

const namesIn = (value: unknown[]): string[] =>
  value.filter((name): name is string => typeof name === "string" && name.trim() !== "");

/** W21: under the warning that VT gets nothing new from its outdoor sensor, which sensor is silent
 * and which rooms' heat VT has cut so far, as the alarm's own entity says — one line each, no room
 * so far said as such. Empty for any other alarm and while this one is not on; a part that is
 * missing or of the wrong type is left out, never guessed. */
export function outdoorSilenceLines(
  t: (key: string, values?: Record<string, string>) => string,
  states: Record<string, HassEntity>,
  key: string,
  entityId: string | null | undefined,
): string[] {
  const entity = key === "alarm_outdoor_silent" && entityId ? states[entityId] : undefined;
  if (entity?.state !== "on") return [];
  const { sensors, rooms_held: held } = entity.attributes;
  const lines: string[] = [];
  const silent = Array.isArray(sensors) ? namesIn(sensors) : [];
  if (silent.length) {
    const names = silent.map((id) => {
      const friendly = states[id]?.attributes.friendly_name;
      return typeof friendly === "string" && friendly.trim() ? friendly : id;
    });
    lines.push(t("checks.outdoor_silent_sensors", { names: names.join(", ") }));
  }
  if (Array.isArray(held)) {
    const rooms = namesIn(held);
    if (rooms.length) lines.push(t("checks.outdoor_silent_rooms", { names: rooms.join(", ") }));
    else if (!held.length) lines.push(t("checks.outdoor_silent_no_rooms"));
  }
  return lines;
}

/** I31.10: `not_applicable` — off because it cannot apply here, not because all is well (ISA-18.2's
 * "suppressed by design", a state of its own). */
export type Severity = "alarm" | "warning" | "unknown" | "not_applicable" | "clear";

export interface AlarmInfo {
  key: string;
  entityId: string;
  severity: Severity;
  /** Why it cannot be judged (`held`, `unknown_input`), the long burn's or the outdoor check's
   * reason, why the circuit the boiler mixes was given back; `null` where there is none. */
  reason: string | null;
  /** The limit an alarm compares with, in the alarm's own unit. */
  limit: number | null;
  /** I16.4: frequent starts' likely cause while raised (`core/starts.py`'s `Cause`); else `null`. */
  cause: string | null;
  /** I31.10: what a trend lacks to be judged, from its entity's attributes; else `null`. */
  shortfall: Shortfall | null;
  /** W32: the circuits too hot now, by name; only where the plugin names them (a house with more
   * than one). */
  circuits?: string[];
  /** W32: whose water a long burn is of — `main_curve`, or the circuit's name; only where the
   * house has more than one water. */
  waterOf?: string;
}

const SEVERITY_ORDER: Severity[] = ["alarm", "warning", "unknown", "not_applicable", "clear"];

/** I31.10: the reasons an alarm that is off gives when it cannot apply here — the burns end with
 * VT's call (the hysteresis drift), no circuit's own flow is ever measured (a circuit's water too
 * hot). Low flow with a bypass has no entity at all: its feature is inactive by the settings. */
export const NOT_APPLICABLE_REASONS: ReadonlySet<string> = new Set(["burns_follow_call", "circuit_not_measured"]);

function severityOf(key: string, entity: HassEntity): Severity {
  const state = entity.state;
  if (state === "unavailable" || state === "unknown") return "unknown";
  if (key === "connection") return state === "off" ? "alarm" : "clear";
  const reason = entity.attributes.reason;
  if (state === "off" && typeof reason === "string" && NOT_APPLICABLE_REASONS.has(reason)) return "not_applicable";
  if (state !== "on") return "clear";
  // A monitor alarm says its level; the long burn and the outdoor sensor are warnings: the
  // plugin's control changes nothing for them. A control alarm is an alarm.
  if (entity.attributes.level === "warning") return "warning";
  if (key === "long_burn" || key === "outdoor_sensor_problem") return "warning";
  return "alarm";
}

/** Every alarm the plugin has, active ones first (alarms, then warnings), then the ones that
 * cannot be judged now, then the clear ones; by key within each. F39: one whose feature is off
 * now — its entity unavailable, its feature `inactive` on the Features sensor (`featuresOf`, the
 * plugin's map of an entity's key to its feature) — is no alarm that cannot be judged: it is left
 * out, as the plugin's alarms command leaves it out (F37). */
export function alarmList(
  entities: Record<string, string>,
  states: Record<string, HassEntity>,
  featuresOf: Record<string, string> = {},
): AlarmInfo[] {
  const keys = Object.keys(entities).filter(
    (key) => key.startsWith("alarm_") || (OTHER_ALARMS as readonly string[]).includes(key),
  );
  const features = states[entities.features ?? ""]?.attributes ?? {};
  const off = (key: string, entity: HassEntity) =>
    entity.state === "unavailable" && featuresOf[key] != null && features[featuresOf[key]] === "inactive";
  const found = keys.flatMap((key): AlarmInfo[] => {
    const entity = states[entities[key]];
    if (!entity || off(key, entity)) return [];
    const attributes = entity.attributes;
    const reason =
      typeof attributes.reason === "string"
        ? attributes.reason
        : SAYS_STATUS.has(key) && typeof attributes.status === "string"
          ? attributes.status
          : null;
    const circuits = Array.isArray(attributes.circuits)
      ? attributes.circuits.filter((name): name is string => typeof name === "string")
      : [];
    return [
      {
        key,
        entityId: entity.entity_id,
        ...(circuits.length ? { circuits } : {}),
        ...(typeof attributes.water_of === "string" ? { waterOf: attributes.water_of } : {}),
        severity: severityOf(key, entity),
        reason,
        limit: typeof attributes.limit === "number" ? attributes.limit : null,
        cause: typeof attributes.cause === "string" ? attributes.cause : null,
        shortfall:
          attributes.samples_window == null
            ? null
            : shortfallOf({
                window: attributes.samples_window,
                samples: attributes.samples,
                needed: attributes.samples_needed,
                hours: attributes.samples_hours,
              }),
      },
    ];
  });
  return found.sort(
    (a, b) =>
      SEVERITY_ORDER.indexOf(a.severity) - SEVERITY_ORDER.indexOf(b.severity) || a.key.localeCompare(b.key),
  );
}

// ---------------------------------------------------------------------------------- the signals

export type SignalStatus = "ok" | "stale" | "unavailable" | "not_mapped";

export interface SignalInfo {
  signal: string;
  status: SignalStatus;
}

const SIGNAL_ORDER: SignalStatus[] = ["unavailable", "stale", "ok", "not_mapped"];

/** Each signal's health from the "Signal problems" sensor: the ones with a problem first, then
 * those that are fine, then those not mapped; in the plugin's own order within each. */
export function signalList(entity: HassEntity | undefined): SignalInfo[] {
  const signals = entity?.attributes.signals;
  if (typeof signals !== "object" || signals === null || Array.isArray(signals)) return [];
  const read = Object.entries(signals as Record<string, unknown>).flatMap(([signal, status]): SignalInfo[] =>
    SIGNAL_ORDER.includes(status as SignalStatus) ? [{ signal, status: status as SignalStatus }] : [],
  );
  return SIGNAL_ORDER.flatMap((status) => read.filter((s) => s.status === status));
}

// ------------------------------------------------------------------------- the building values

/** W34: the heating days after which the days give a first, early value (`EARLY_MIN_DAYS` in
 * `core/building.py`): a sentence of "N of 3 heating days" counts towards it. */
export const EARLY_MIN_DAYS = 3;

/** W34: the width, in kelvin, of a threshold's likely range from which the page says it rests
 * mostly on what is usual for houses (the plan's "8 K"). */
export const THRESHOLD_VAGUE_K = 8;

/** What a value still waits for before it counts (`core/building.py`, `WaitsFor`). */
export type WaitsFor = "days" | "spread" | "accuracy";
const WAITS_FOR: readonly string[] = ["days", "spread", "accuracy"];

/** The sources of a value in use that rest on a value that counts, or on one the user entered
 * (`default`, `suggested` and `early` do not). */
const COUNTING_SOURCES: readonly string[] = ["measured", "learned", "entered"];

/** W34: how far the measuring of a value has got, while it does not count; each figure `null`
 * where the plugin gave none, or none that is a finite number. */
export interface BuildingProgress {
  /** `null` where the plugin named no known reason. */
  waitsFor: WaitsFor | null;
  days: number | null;
  daysNeeded: number | null;
  /** The outdoor spread of the days and what is needed, a difference in Home Assistant's unit. */
  spread: number | null;
  spreadNeeded: number | null;
  /** The early value's accuracy: a whole percent for the loss, a difference in Home Assistant's
   * unit for the threshold. */
  accuracy: number | null;
  likelyRange: [number, number] | null;
  /** The threshold's own early temperature, in Home Assistant's unit. */
  early: number | null;
}

/** W34: a reset that can be undone, as the plugin tells it. */
export interface BuildingReset {
  /** Milliseconds since the epoch. */
  at: number;
  daysBefore: number | null;
  daysSince: number | null;
}

export interface BuildingValue {
  value: number | null;
  unit: string;
  /** default, suggested, entered, measured, learned or early. */
  source: string | null;
  confidence: number | null;
  entered: number | null;
  /** The fit, only where it counts: one that does not is never told as measured (W34). */
  measured: number | null;
  measuredConfidence: number | null;
  measuredRange: [number, number] | null;
  mismatch: boolean;
  /** The value shown is an early one (the loss's state), which nothing uses yet. */
  early: boolean;
  /** `null` where the value counts, or the plugin does not say how far it has got (an older
   * one). */
  progress: BuildingProgress | null;
  /** `null` where no reset can be undone. */
  reset: BuildingReset | null;
}

/** The load check's details that wait for the house to be measured (`core/diagnosis.py`,
 * `LoadMissing`), with the building values each waits for. */
const HOUSE_WAITS: Readonly<Record<string, readonly ("loss_coefficient" | "heating_threshold")[]>> = {
  house_not_measured: ["loss_coefficient", "heating_threshold"],
  heat_loss_not_measured: ["loss_coefficient"],
  heating_threshold_not_measured: ["heating_threshold"],
};

/** The building value whose measuring the load check waits for: of two the one with the fewer days,
 * as each is counted from its own reset on. `null` where the check waits for something else, or
 * the plugin does not say how far the measuring is. */
export function houseWait(
  detail: string | undefined,
  value: (key: "loss_coefficient" | "heating_threshold") => BuildingValue | null,
): BuildingValue | null {
  const waits = detail != null && Object.hasOwn(HOUSE_WAITS, detail) ? HOUSE_WAITS[detail] : [];
  let found: BuildingValue | null = null;
  let fewest = Number.POSITIVE_INFINITY;
  for (const key of waits) {
    const measured = value(key);
    const days = measured?.progress?.days;
    if (days == null || days >= fewest) continue;
    found = measured;
    fewest = days;
  }
  return found;
}

/** A number an attribute holds, only where it is finite: a missing or wrong-typed one — a text, a
 * NaN, an infinity — is `null`, never shown as a figure. */
const numberAttribute = (value: unknown): number | null =>
  typeof value === "number" && Number.isFinite(value) ? value : null;

/** A pair of finite numbers, lower first; anything else `null`. */
function pairAttribute(value: unknown): [number, number] | null {
  if (!Array.isArray(value) || value.length !== 2) return null;
  const [low, high] = value as unknown[];
  const a = numberAttribute(low);
  const b = numberAttribute(high);
  return a == null || b == null ? null : a <= b ? [a, b] : [b, a];
}

/** A whole number of days, 0 or more; else `null`. */
const countAttribute = (value: unknown): number | null => {
  const found = numberAttribute(value);
  return found != null && found >= 0 ? found : null;
};

/** A building value's sensor read: the value in use with its source, and the entered and
 * measured values beside it. W34: a measured value that does not count (the plugin says what it
 * waits for) is not given as measured; how far the measuring has got, and a reset that can be
 * undone, come beside. */
export function buildingValue(entity: HassEntity | undefined): BuildingValue | null {
  if (!entity) return null;
  const a = entity.attributes;
  const source = typeof a.source === "string" ? a.source : null;
  const waits = typeof a.waits_for === "string" ? a.waits_for : null;
  // A fit counts only where the plugin names no wait AND the value in use rests on a value that
  // counts or was entered: before the first analysis after a start `waits_for` is not there yet,
  // and a stored fit that does not count must not be shown as measured then.
  const counts = waits == null && (source == null || COUNTING_SOURCES.includes(source));
  const progress: BuildingProgress | null =
    waits == null
      ? null
      : {
          waitsFor: WAITS_FOR.includes(waits) ? (waits as WaitsFor) : null,
          days: countAttribute(a.heating_days),
          daysNeeded: countAttribute(a.heating_days_needed),
          spread: countAttribute(a.outdoor_spread),
          spreadNeeded: countAttribute(a.outdoor_spread_needed),
          accuracy: countAttribute(a.accuracy),
          likelyRange: pairAttribute(a.likely_range),
          early: numberAttribute(a.early),
        };
  const resetAt = typeof a.reset_at === "string" ? Date.parse(a.reset_at) : Number.NaN;
  return {
    value: numberOf(entity.state),
    unit: typeof a.unit_of_measurement === "string" ? a.unit_of_measurement : "",
    source,
    confidence: numberAttribute(a.confidence),
    entered: numberAttribute(a.entered),
    measured: counts ? numberAttribute(a.measured) : null,
    measuredConfidence: counts ? numberAttribute(a.measured_confidence) : null,
    measuredRange: counts ? pairAttribute(a.measured_range) : null,
    mismatch: a.mismatch === true,
    early: source === "early",
    progress,
    reset: Number.isFinite(resetAt)
      ? { at: resetAt, daysBefore: countAttribute(a.reset_days_before), daysSince: countAttribute(a.reset_days_since) }
      : null,
  };
}

/** W34: whether a building value has anything to forget — a fit, an early value, or heating days
 * counted since its last reset — so the reset works while only an early value is shown. */
export function hasSomethingToReset(value: BuildingValue): boolean {
  const progress = value.progress;
  return (
    value.measured != null ||
    value.early ||
    (progress != null && ((progress.days ?? 0) > 0 || progress.early != null))
  );
}

// ------------------------------------------------- the minimum flow temperature for mild weather

/** The evidence's states in which nothing is proposed (`core/lowest_water.py`, SuggestionState). */
const NOTHING_PROPOSED = ["no_data", "inactive", "good_enough", "not_applicable", "short_everywhere", "undecided"];

/** I20.6: the page text that says why the minimum flow temperature for mild weather proposes
 * nothing now, by its evidence's state; `null` while it proposes a value, or its state is not
 * known. */
export function lowestWaterWhy(entity: HassEntity | undefined): string | null {
  const state = entity?.attributes.state;
  return typeof state === "string" && NOTHING_PROPOSED.includes(state) ? `checks.lowest_water_why.${state}` : null;
}

/** W53: the words that stand in the value's place while the sensor has none (a temperature
 * sensor takes no text), by the evidence's state; `null` for a state with no words of its own,
 * where the page shows "—". */
const LOWEST_WATER_WORDS: Record<string, string> = {
  good_enough: "checks.lowest_water_no_change",
  no_data: "checks.lowest_water_counting",
  short_everywhere: "checks.lowest_water_no_value",
  undecided: "checks.lowest_water_cannot_tell",
  inactive: "checks.lowest_water_none",
  not_applicable: "checks.lowest_water_none",
};

export function lowestWaterWords(entity: HassEntity | undefined): string | null {
  const state = entity?.attributes.state;
  return typeof state === "string" ? (LOWEST_WATER_WORDS[state] ?? null) : null;
}

/** W53: the water band the evidence judges, with its burns, where the plugin tells it; every
 * figure `null` where it is missing or no finite number. The band and the outdoor temperature
 * are in Home Assistant's unit. */
export interface LowestWaterLook {
  /** The judged band, as its two edges (a 2 K band: 30 and 32). */
  band: [number, number] | null;
  /** The burns counted in that band (every kind), and the burns a band needs. */
  counted: number | null;
  needed: number | null;
  /** W54: the burns of that band that could not be judged. */
  undecided: number | null;
  /** The outdoor temperature of the estimate from the boiler's power. */
  outdoor: number | null;
}

export function lowestWaterLook(entity: HassEntity | undefined): LowestWaterLook {
  const a = entity?.attributes ?? {};
  const from = numberAttribute(a.reference);
  const to = numberAttribute(a.reference_to);
  const band: [number, number] | null = from != null && to != null && to > from ? [from, to] : null;
  const bands: unknown[] = Array.isArray(a.bands) ? a.bands : [];
  const found = bands.find(
    (b): b is Record<string, unknown> =>
      typeof b === "object" && b !== null && !Array.isArray(b) && (b as Record<string, unknown>).from === from,
  );
  return {
    band,
    counted: countAttribute(found?.counted),
    needed: countAttribute(a.band_burns_needed),
    undecided: countAttribute(a.undecided_burns),
    outdoor: numberAttribute(a.estimate_outdoor),
  };
}

// ---------------------------------------------------------------------------- the outdoor cut-off

/** W33: the outdoor cut-off's status (`core/outdoor_cutoff.py`'s `CutoffStatus`), as Control
 * state's `outdoor_cutoff` gives it. */
export const CUTOFF_STATUSES = ["off", "holding", "below", "no_live_reading", "invalid"] as const;
export type CutoffStatus = (typeof CUTOFF_STATUSES)[number];

/** Where the outdoor value the curve (and so the cut-off) reads comes from (`outdoor_source`). */
const OUTDOOR_SOURCES = ["sensor", "weather", "held", "average_24h", "cold_day"];

/** The modes in which control writes to the boiler as it decides: only there does the cut-off hold
 * heating off; elsewhere its status "holding" means "would hold" (`entity.py`,
 * `CUTOFF_HOLDING_MODES`). */
const CUTOFF_HOLDING_MODES = ["heating", "idle", "fallback"];

/** The outdoor cut-off as Control state shows it; every figure `null` where it is missing or not
 * a finite number. Temperatures in °C, the band in kelvin (the plugin's attributes are in Home
 * Assistant's unit and are read back here). */
export interface OutdoorCutoff {
  status: CutoffStatus;
  /** Control controls the boiler now: its status "holding" is then a hold; where it does not,
   * "holding" only means "would hold". */
  controlling: boolean;
  /** When the status began, milliseconds since the epoch. */
  since: number | null;
  threshold: number | null;
  band: number | null;
  /** The outdoor value read, and where it comes from. */
  outdoor: number | null;
  source: string | null;
}

/** A number an attribute holds, in Home Assistant's unit, as °C — and an outdoor temperature the
 * page may show (`drawable`: finite, within −40…+40 °C, so a threshold of 500, or a °F value read
 * as °C, counts as missing); else `null`. */
function cutoffTemperature(value: unknown): number | null {
  if (typeof value !== "number") return null;
  const celsius = attributeCelsius(value);
  return drawable(celsius) ? celsius : null;
}

/** W33: the cut-off from Control state's attributes; `null` where there is no status (an older
 * plugin, control not run yet — its attributes `null` —, a malformed or unknown status). Nothing
 * is filled in: a figure that is missing or no number is `null`. */
export function outdoorCutoff(control: HassEntity | undefined): OutdoorCutoff | null {
  const a = control?.attributes;
  if (!control || typeof a !== "object" || a === null) return null;
  const status = a.outdoor_cutoff;
  if (typeof status !== "string" || !(CUTOFF_STATUSES as readonly string[]).includes(status)) return null;
  const since = typeof a.outdoor_cutoff_since === "string" ? Date.parse(a.outdoor_cutoff_since) : Number.NaN;
  const band =
    typeof a.outdoor_cutoff_band === "number" && Number.isFinite(a.outdoor_cutoff_band) && a.outdoor_cutoff_band >= 0
      ? differenceFromShown(a.outdoor_cutoff_band)
      : null;
  return {
    status: status as CutoffStatus,
    controlling: CUTOFF_HOLDING_MODES.includes(control.state),
    since: Number.isFinite(since) ? since : null,
    threshold: cutoffTemperature(a.outdoor_cutoff_threshold),
    band,
    outdoor: cutoffTemperature(a.curve_outdoor_now),
    source:
      typeof a.outdoor_source === "string" && OUTDOOR_SOURCES.includes(a.outdoor_source) ? a.outdoor_source : null,
  };
}
