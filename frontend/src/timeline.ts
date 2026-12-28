// The last 24 h (docs/en/development/plans/plan-i10-boiler-page.md, I10.3d): Home Assistant's recorded
// history of the entities the overview reads, turned into the states of any moment — so the whole
// overview can show that moment — and into the chart's series. Pure. Nothing of VT: the rooms
// calling at a moment are the plugin's own count and circuits, the call its "Heat call"
// (plan-i12-vtherm-api.md, decision 6).
import { numberOf, pickedId } from "./format";
import { MIXING_STATES, colourOf, isMixing, ownWater, type MixingState } from "./mixing";
import { dayOfMonth, nextMidnight, uses12Hours, wallClock } from "./time";
import { attributeCelsius, celsiusOf, toShown } from "./units";
import type { HassEntity, Installation } from "./types";

export const HOUR_MS = 3600000;

/** One recorded state as Home Assistant's history answers it: state, attributes where they
 * changed, last updated (seconds). */
export interface RecordedState {
  s: string;
  a?: Record<string, unknown>;
  lu: number;
}

export interface Sample {
  t: number; // ms
  state: string;
  attributes: Record<string, unknown>;
}

export type History = Record<string, Sample[]>;

/** The entities the overview reads: the boiler's signals, the plugin's own entities, the
 * weather, the helper VT's central boiler switches (I14.16), and the user's hot-water setpoint
 * entity and on/off (I14.20) — their states at any moment of the day. W38-D2: every id returned
 * is a picked one (`pickedId`: a string with content other than blanks), as Home Assistant
 * refuses the whole history read for one blank or non-string id, and every chart would fail. */
export function watchedEntities(installation: Installation): string[] {
  const own = ["control_state", "control_setpoint", "demand_count", "boiler_called", "control"]
    .map((key) => installation.entities[key])
    .filter(pickedId);
  // I29.3: each mixing circuit's mixed water and setpoint, for its own chart and lane; I30: every
  // circuit's own supply and return (a straight circuit's are the boiler's, read already).
  const mixing = installation.circuits.flatMap((circuit) => [
    ...(isMixing(circuit) ? [circuit.mixing_sensor, circuit.mixing_setpoint] : []),
    ...(ownWater(circuit) ? [circuit.supply_sensor, circuit.return_sensor] : []),
  ]);
  const controls = installation.hot_water_controls ?? {};
  const hotWater = [controls.dhw_setpoint_control, controls.dhw_enable_control].filter(pickedId);
  return [
    ...new Set<string>(
      [
        ...Object.values(installation.signals),
        ...own,
        installation.weather,
        installation.heat_demand,
        ...hotWater,
        ...mixing,
      ].filter(pickedId),
    ),
  ];
}

/** I14.20: the hot-water temperature and its setpoint over the day — the boiler's confirmed one,
 * else a water heater's or a climate's own target (a number picked alone is the setpoint signal
 * already). */
export function hotWaterSeries(
  installation: Installation,
  history: History,
): { temperature: Series; setpoint: Series } {
  const signals = installation.signals;
  const control = installation.hot_water_controls?.dhw_setpoint_control;
  const setpoint = signals.dhw_setpoint
    ? temperatures(history[signals.dhw_setpoint])
    : control?.startsWith("water_heater.") || control?.startsWith("climate.")
      ? temperatures(history[control], "temperature")
      : [];
  return {
    temperature: signals.dhw_temperature ? temperatures(history[signals.dhw_temperature]) : [],
    setpoint,
  };
}

export type LaneKey = "demand" | "flame" | "ch" | "dhw" | "mixing";

/** One of the boiler's states over the day (I14.16, N29): when it was on, and whether it is on
 * at the moment shown (`null` where unknown then). */
export interface Lane {
  key: LaneKey;
  stretches: [start: number, end: number][];
  on: boolean | null;
  /** I29.3: a mixing circuit's lane — its ID, its name, its colour (`mixing.ts`), the stretches
   * its valve was closed for safety, and the drive's state at the moment. */
  circuit?: { id: string; name: string; colour: number; safety: [start: number, end: number][]; state: MixingState | null };
}

/** The boiler's states, one lane each, in this order: heat demand — when VT asked for heat, by
 * the helper its central boiler switches, else the plugin's "Heat call" —, the flame, central
 * heating and hot water. Only those whose entity is picked; a lane with nothing recorded shows
 * empty. */
export function stateLanes(
  installation: Installation,
  history: History,
  from: number,
  to: number,
  at: number,
): Lane[] {
  const sources: [LaneKey, string | undefined][] = [
    ["demand", installation.heat_demand ?? installation.entities.boiler_called],
    ["flame", installation.signals.flame],
    ["ch", installation.signals.ch_active],
    ["dhw", installation.signals.dhw_active],
  ];
  const out: Lane[] = [];
  for (const [key, entity] of sources) {
    if (!entity) continue;
    const samples = history[entity];
    const now = sampleAt(samples, at)?.state;
    out.push({
      key,
      stretches: stretches(samples, from, to, (s) => s === "on"),
      on: now === "on" ? true : now === "off" ? false : null,
    });
  }
  return out;
}

/** I29.3: what a mixing circuit's chart and lane draw — its mixed water from its sensor, read
 * in the sensor's own unit, its setpoint from the plugin's recorded sensor, the stretches its
 * drive ran the valve and those it was closed for safety (the setpoint's recorded
 * `drive_state`), and the drive's state at `at`. Each `null` or empty where its entity is not
 * named or has no history: the first hours after an update, an older plugin. */
export interface MixingDay {
  id: string;
  name: string;
  colour: number;
  mixed: Series;
  setpoint: Series;
  driven: [start: number, end: number][];
  safety: [start: number, end: number][];
  state: MixingState | null;
  /** Whether the plugin names its setpoint's sensor: without it (an older plugin) no lane. */
  recorded: boolean;
}

/** The drive's states that run the valve (`core/mixing.py`): regulating, fully open, held. */
const DRIVEN: ReadonlySet<string> = new Set(["regulating", "full_open", "held"]);

/** I29.3: each mixing circuit's day, in the settings' order and its colour as on the curve
 * card; none for an installation without one, whose chart stays as it was. */
export function mixingDays(installation: Installation, history: History, from: number, to: number, at: number): MixingDay[] {
  return installation.circuits.filter(isMixing).map((circuit, k) => {
    const sensor = typeof circuit.mixing_sensor === "string" ? history[circuit.mixing_sensor] : undefined;
    const own = typeof circuit.mixing_setpoint === "string" ? history[circuit.mixing_setpoint] : undefined;
    const drive = (s: Sample) => s.attributes.drive_state;
    const state = sampleAt(own, at);
    const code = state ? drive(state) : null;
    return {
      id: circuit.id,
      name: circuit.name,
      colour: colourOf(k),
      mixed: temperatures(sensor),
      setpoint: temperatures(own),
      driven: stretchesBy(own, from, to, (s) => DRIVEN.has(String(drive(s)))),
      safety: stretchesBy(own, from, to, (s) => drive(s) === "safety"),
      state: MIXING_STATES.find((known) => known === code) ?? null,
      recorded: typeof circuit.mixing_setpoint === "string" && circuit.mixing_setpoint.length > 0,
    };
  });
}

/** I30: a circuit's day on its own chart — its supply (a mixing valve the plugin runs: its mixed
 * water) and its return from its own sensors, and for a mixing valve the plugin runs its setpoint,
 * lane and safety closes (`MixingDay`). In the settings' order; a mixing valve the plugin runs in
 * its colour on the curve card, the others after them. Each series empty where its entity is not
 * named or has no history. A circuit fed straight from the boiler has none: the boiler's chart is
 * its. */
export interface CircuitDay {
  id: string;
  name: string;
  colour: number;
  supply: Series;
  ret: Series;
  supplyNamed: boolean;
  returnNamed: boolean;
  mixing: MixingDay | null;
}

export function circuitDays(installation: Installation, history: History, from: number, to: number, at: number): CircuitDay[] {
  const mixing = new Map(mixingDays(installation, history, from, to, at).map((day) => [day.id, day]));
  let next = mixing.size;
  const named = (id: string | null | undefined): id is string => typeof id === "string" && id.length > 0;
  return installation.circuits.flatMap((circuit) => {
    if (!ownWater(circuit)) return [];
    const day = mixing.get(circuit.id) ?? null;
    const supply = named(circuit.supply_sensor) ? circuit.supply_sensor : circuit.mixing_sensor;
    const ret = circuit.return_sensor;
    if (!named(supply) && !named(ret) && !day) return [];
    return [
      {
        id: circuit.id,
        name: circuit.name,
        colour: day ? day.colour : colourOf(next++),
        supply: named(supply) ? temperatures(history[supply]) : [],
        ret: named(ret) ? temperatures(history[ret]) : [],
        supplyNamed: named(supply),
        returnNamed: named(ret),
        mixing: day,
      },
    ];
  });
}

/** I29.3: a mixing circuit's lane among the boiler's work: driven, closed for safety. */
export function mixingLane(day: MixingDay): Lane {
  return {
    key: "mixing",
    stretches: day.driven,
    on: day.state == null ? null : DRIVEN.has(day.state),
    circuit: { id: day.id, name: day.name, colour: day.colour, safety: day.safety, state: day.state },
  };
}

/** The history in time order, each sample carrying the attributes in force then. */
export function parseHistory(answer: Record<string, RecordedState[]>): History {
  const out: History = {};
  for (const [entityId, states] of Object.entries(answer)) {
    let attributes: Record<string, unknown> = {};
    out[entityId] = [...states]
      .sort((x, y) => x.lu - y.lu)
      .map((state) => {
        if (state.a) attributes = state.a;
        return { t: state.lu * 1000, state: state.s, attributes };
      });
  }
  return out;
}

/** The history kept current from the states Home Assistant sends the browser, with no further
 * query to the recorder: each of `entities` gets its state as a new sample once it was updated
 * after its last one (a state with no readable time is left out), and the samples before `from`
 * are dropped but the last of them, which tells the state at the window's start. The same history
 * back when nothing changed. */
export function advanceHistory(
  history: History,
  states: Record<string, HassEntity>,
  entities: string[],
  from: number,
): History {
  let out: History | null = null;
  const put = (entityId: string, samples: Sample[]) => {
    out ??= { ...history };
    out[entityId] = samples;
  };
  for (const entityId of entities) {
    const entity = states[entityId];
    if (!entity) continue;
    const t = Date.parse(entity.last_updated);
    const samples = history[entityId] ?? [];
    if (Number.isFinite(t) && (!samples.length || t > samples[samples.length - 1].t)) {
      put(entityId, [...samples, { t, state: entity.state, attributes: entity.attributes }]);
    }
  }
  for (const [entityId, samples] of Object.entries(out ?? history)) {
    let old = 0;
    while (old + 1 < samples.length && samples[old + 1].t <= from) old++;
    if (old) put(entityId, samples.slice(old));
  }
  return out ?? history;
}

/** The last sample at or before `t`; `undefined` before the first. */
export function sampleAt(samples: Sample[] | undefined, t: number): Sample | undefined {
  if (!samples?.length || samples[0].t > t) return undefined;
  let lo = 0;
  let hi = samples.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (samples[mid].t <= t) lo = mid;
    else hi = mid - 1;
  }
  return samples[lo];
}

/** Home Assistant's states as they were at `t`: each recorded entity as it stood then (unknown
 * before its first record), every entity the recorder has nothing of as it is now. */
export function statesAt(
  history: History,
  t: number,
  now: Record<string, HassEntity>,
): Record<string, HassEntity> {
  const out: Record<string, HassEntity> = { ...now };
  for (const [entityId, samples] of Object.entries(history)) {
    if (!samples.length) continue;
    const sample = sampleAt(samples, t);
    const stamp = new Date(sample?.t ?? t).toISOString();
    out[entityId] = {
      entity_id: entityId,
      state: sample?.state ?? "unknown",
      attributes: sample?.attributes ?? now[entityId]?.attributes ?? {},
      last_changed: stamp,
      last_updated: stamp,
    };
  }
  return out;
}

/** A value over time; `null` while it is unknown — a gap, never the last value carried on. */
export type Series = [t: number, value: number | null][];

/** A number over time — the state, or one attribute of it — `null` where it is unknown. */
export function numbers(samples: Sample[] | undefined, attribute?: string): Series {
  return (samples ?? []).map((sample) => {
    const raw = attribute ? sample.attributes[attribute] : sample.state;
    const value = typeof raw === "number" ? raw : numberOf(typeof raw === "string" ? raw : null);
    return [sample.t, Number.isFinite(value) ? value : null];
  });
}

/** I14.13: a temperature over time in °C — the state in the entity's own unit at each moment,
 * or an attribute in Home Assistant's (the plugin's own, a climate's or a water heater's);
 * `null` where it is unknown, or in a unit that is no temperature's. */
export function temperatures(samples: Sample[] | undefined, attribute?: string): Series {
  return (samples ?? []).map((sample) => {
    if (attribute) return [sample.t, attributeCelsius(sample.attributes[attribute])];
    return [sample.t, celsiusOf(numberOf(sample.state), sample.attributes.unit_of_measurement)];
  });
}

/** The water the plugin asks for over time, in °C, from its control setpoint sensor: the
 * `requested` attribute where a sample holds it — the states Home Assistant sends the open page —
 * else the sensor's state, the setpoint the boiler confirmed. The recorder keeps no `requested`
 * (it changes with every write), only the state, so the hours before the page opened read the
 * confirmed setpoint: the same water, once the boiler took it (I15.2: the line was empty there
 * before). `null` where unknown: control off, or not confirmed yet. */
export function requestedWater(samples: Sample[] | undefined): Series {
  return (samples ?? []).map((sample) => {
    if ("requested" in sample.attributes) return [sample.t, attributeCelsius(sample.attributes.requested)];
    return [sample.t, celsiusOf(numberOf(sample.state), sample.attributes.unit_of_measurement)];
  });
}

/** A series in °C as the chart draws it: in Home Assistant's unit. */
export function shownSeries(series: Series): Series {
  return series.map(([t, v]) => [t, v == null ? null : toShown(v)]);
}

/** Whether a series holds any known value. */
export function known(series: Series): boolean {
  return series.some(([, v]) => v != null);
}

/** A series' value at `t`: the last at or before it. */
export function valueAt(series: Series, t: number): number | null {
  let found: number | null = null;
  for (const [time, value] of series) {
    if (time > t) break;
    found = value;
  }
  return found;
}

/** The stretches within `from`–`to` while `on` holds for the entity's state. */
export function stretches(
  samples: Sample[] | undefined,
  from: number,
  to: number,
  on: (state: string) => boolean,
): [start: number, end: number][] {
  return stretchesBy(samples, from, to, (sample) => on(sample.state));
}

/** I29.3: the same, judged on the whole sample — its attributes too. */
export function stretchesBy(
  samples: Sample[] | undefined,
  from: number,
  to: number,
  on: (sample: Sample) => boolean,
): [start: number, end: number][] {
  const out: [number, number][] = [];
  let start: number | null = null;
  const list = samples ?? [];
  const before = sampleAt(list, from);
  if (before && on(before)) start = from;
  for (const sample of list) {
    if (sample.t <= from || sample.t > to) continue;
    if (on(sample) && start == null) start = sample.t;
    if (!on(sample) && start != null) {
      out.push([start, sample.t]);
      start = null;
    }
  }
  if (start != null) out.push([start, to]);
  return out;
}

/** A step path of a series in a `width` × `height` box over `from`–`to` and `low`–`high`: each
 * value holds until the next, as Home Assistant's states do. */
export function stepPath(
  series: Series,
  from: number,
  to: number,
  low: number,
  high: number,
  width: number,
  height: number,
): string {
  const x = (t: number) => ((Math.min(to, Math.max(from, t)) - from) / (to - from)) * width;
  const y = (v: number) => ((high - v) / (high - low)) * height;
  let path = "";
  let drawing = false;
  for (let i = 0; i < series.length; i++) {
    const [t, v] = series[i];
    const next = i + 1 < series.length ? series[i + 1][0] : to;
    if (next <= from || t >= to) continue;
    if (v == null) {
      drawing = false; // unknown: a gap
      continue;
    }
    const start = Math.max(t, from);
    path += `${drawing ? "L" : "M"}${x(start).toFixed(1)} ${y(v).toFixed(1)}L${x(next).toFixed(1)} ${y(v).toFixed(1)}`;
    drawing = true;
  }
  return path;
}

/** A range for the chart's values, in the unit shown: whole tens around them, at least 20
 * wide. */
export function rangeOf(series: Series[]): [low: number, high: number] {
  const values = series.flat().flatMap(([, v]) => (v == null ? [] : [v]));
  if (!values.length) return [20, 60];
  let low = Math.floor((Math.min(...values) - 2) / 10) * 10;
  let high = Math.ceil((Math.max(...values) + 2) / 10) * 10;
  if (high - low < 20) high = low + 20;
  return [low, high];
}

/** The hours on the time axis, every `stepHours`, as `HH:MM` in the user's language. */
export function hourTicks(
  from: number,
  to: number,
  stepHours: number,
  language: string,
  timeZone?: string,
): { t: number; label: string }[] {
  const out: { t: number; label: string }[] = [];
  const first = Math.ceil(from / (stepHours * HOUR_MS)) * stepHours * HOUR_MS;
  for (let t = first; t <= to; t += stepHours * HOUR_MS) {
    out.push({ t, label: clock(t, language, timeZone) });
  }
  return out;
}

/** A moment's time of day as Home Assistant writes it: "20:00" or "08:00" in 24 hours, "8:00 PM"
 * in 12 — the hour's two digits only in 24 hours. ``language``: the user's locale
 * (``time.userLocale``), which carries the profile's time format. */
export function clock(t: number, language: string, timeZone?: string): string {
  try {
    const hour = uses12Hours(language) ? "numeric" : "2-digit";
    return new Intl.DateTimeFormat(language, { hour, minute: "2-digit", timeZone }).format(t);
  } catch {
    return wallClock(t, timeZone);
  }
}

/** A day as the axes name it: the weekday, short, and the day of the month ("Thu 3"). */
export function dayLabel(t: number, language: string, timeZone?: string): string {
  try {
    return new Intl.DateTimeFormat(language, { weekday: "short", day: "numeric", timeZone }).format(t);
  } catch {
    return String(dayOfMonth(t, timeZone));
  }
}

/** A day by its day and month ("29.11", "11/29"): where a weekday does not fit — under the
 * bars of the burner's starts — or says nothing, as over a year of days. */
export function shortDayLabel(t: number, language: string, timeZone?: string): string {
  try {
    return new Intl.DateTimeFormat(language, { day: "numeric", month: "numeric", timeZone }).format(t);
  } catch {
    return String(dayOfMonth(t, timeZone));
  }
}

/** The time axis of a window (I18.3): within a day and a half, the hours as the last 24 h always
 * had them; over more, each midnight within it, every other one on a narrow screen past 4 days —
 * none within 4 % of either end, where its label would leave the card (a day from midnight to
 * midnight has a tick at both). */
export function axisTicks(
  from: number,
  to: number,
  narrow: boolean,
  language: string,
  timeZone?: string,
): { t: number; label: string }[] {
  const margin = (to - from) * 0.04;
  const inside = (tick: { t: number }) => tick.t >= from + margin && tick.t <= to - margin;
  if (to - from <= 36 * HOUR_MS) return hourTicks(from, to, narrow ? 8 : 4, language, timeZone).filter(inside);
  const every = narrow && to - from > 4 * 24 * HOUR_MS ? 2 : 1;
  const out: { t: number; label: string }[] = [];
  let k = 0;
  for (let t = nextMidnight(from, timeZone); t < to; t = nextMidnight(t, timeZone), k++) {
    if (k % every === 0) out.push({ t, label: dayLabel(t, language, timeZone) });
  }
  return out.filter(inside);
}

/** Where a time axis's label sits, at `share` % of the axis (0–100): at its tick, moved back by
 * the same share of its own width — centred in the middle, its start at the left end, its end at
 * the right end —, so no label leaves the axis, whatever the hour and the width. Every time axis
 * of the page places its labels so: one simply centred left its card when an hour fell near an
 * end — the Journal's just after 18:00, the Burner tab's "00:00" just after 23:00 (CI, 2026-12-07). */
export function tickStyle(share: number): string {
  const at = Math.min(100, Math.max(0, share)).toFixed(3);
  return `left: ${at}%; transform: translateX(-${at}%)`;
}

/** The least width of a stretch's bar on a lane, % of the lane: a burn of a few seconds shows. */
export const MIN_BAR_PERCENT = 0.25;

/** The least width of a stretch's bar on a lane, in px: a caller's CSS (`min-width`) and `barStyle`
 * both read this one value, so the bar's place and its drawn width cannot drift apart. */
export const BAR_MIN_PX = 2;

/** Where a stretch [a, b] of a lane over [from, to] is drawn: its share of the lane, at least
 * MIN_BAR_PERCENT wide, and never past either end — the stretch cut to the lane, and a bar at the
 * lane's end drawn from that end back (`right: 0`), so its least width, in % or the style's own
 * px, grows inwards. A caller whose CSS gives the bar a least width in px (`min-width`) passes it
 * as `minPx`: a bar that width would push past the lane's end then starts at most that far from
 * it, so its right edge is the lane's end at most (on a narrow lane 0.25 % is under 2 px: the day
 * chart at 390 px, CI 2026-12-22). A share that cannot be computed (a time that is not a number)
 * counts as the lane's start. A burn begun just before the end of the time shown, at its least
 * width, came 3 px past the card (the dashboard's last 24 h at 06:00 and 07:00,
 * `npm run e2e:hours`, 2026-12-07). */
export function barStyle(a: number, b: number, from: number, to: number, minPx = 0): string {
  const span = to - from;
  const share = (t: number) => {
    if (!(span > 0)) return 0;
    const at = ((t - from) / span) * 100;
    return Number.isNaN(at) ? 0 : Math.min(100, Math.max(0, at));
  };
  const start = share(a);
  const width = Math.min(100, Math.max(MIN_BAR_PERCENT, share(b) - start));
  if (start + width >= 100) return `right: 0%; width: ${width.toFixed(3)}%`;
  const left =
    Number.isFinite(minPx) && minPx > 0
      ? `min(${start.toFixed(3)}%, calc(100% - ${minPx.toFixed(3)}px))`
      : `${start.toFixed(3)}%`;
  return `left: ${left}; width: ${width.toFixed(3)}%`;
}

/** A moment of a window, as the scrubber and the cards name it: its clock time, with its day
 * where the window is not the day up to now — over more than a day and a half, or in the past. */
export function momentLabel(
  t: number,
  window: { from: number; to: number; live: boolean },
  language: string,
  timeZone?: string,
): string {
  const time = clock(t, language, timeZone);
  return window.live && window.to - window.from <= 36 * HOUR_MS ? time : `${dayLabel(t, language, timeZone)} ${time}`;
}

