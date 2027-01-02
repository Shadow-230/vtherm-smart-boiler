// W61: the limit of open valves as the page tells it — the plugin's "Heating held" (its state and
// `reason`, `may_start`, `start_above`, `stop_below`, `openings_sum`, `openings_not_known`), the
// lock's alarm (`alarm_valves_not_known`: `rooms`, `valves`, `circuits`) and the Heat call's
// reasons `valves_too_closed`, `small_rooms_wait` (W66: rooms too small to heat alone are what
// keeps heating off; no figures are told), `valves_not_known`, `valves_opening`. W67: near
// freezing, rooms that ask for heat lift the limits (`limits_lifted_by`). W4: the least
// pause after heating (`least_pause`) is told beside them, in the same places, as the plugin's other
// hold. W9:
// so is `only_held_valves` — no room calls but those whose valves the plugin holds open for the
// boiler's pump —, and which rooms those are (`roomsHeldOpen`).
// Pure: a value that is missing, unavailable, of the wrong type or not finite leaves its figure
// out and breaks nothing, so an older plugin beside a newer page, and the other way round, show
// what they have. Nothing here says "VT does not call": the limit and the pause are the plugin's
// own holds.
import type { HassEntity, Installation } from "./types";

/** The Heat call's and Control state's reasons of the plugin's own holds (R17), in the order of
 * "Who wins": the least pause comes before the limit of open valves, held valves alone (R40) last. */
export const VALVE_REASONS = [
  "least_pause",
  "valves_not_known",
  "valves_too_closed",
  "small_rooms_wait",
  "valves_opening",
  "only_held_valves",
] as const;
export type ValveReason = (typeof VALVE_REASONS)[number];

/** A reading the page can take as such: the code, else `null`. */
export function valveReason(value: unknown): ValveReason | null {
  return typeof value === "string" && (VALVE_REASONS as readonly string[]).includes(value)
    ? (value as ValveReason)
    : null;
}

/** The Heat call's `call_reason` as the call is read: from the Heat call where it reads on or
 * off, else from Control state. Whatever the entity holds — the caller tests it. */
export function heatCallReason(called: HassEntity | undefined, control: HassEntity | undefined): unknown {
  const fromHeatCall = called?.state === "on" || called?.state === "off";
  return (fromHeatCall ? called : control)?.attributes?.call_reason;
}

/** A sum of openings, percent points: a finite number, 0 or more; else `null`. */
function sumOf(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) && value >= 0 ? value : null;
}

/** A starting or stopping sum: a finite number above 0; else `null`. */
function limitOf(value: unknown): number | null {
  return typeof value === "number" && Number.isFinite(value) && value > 0 ? value : null;
}

/** A count: a whole number, 0 or more; else `null`. */
function countOf(value: unknown): number | null {
  return typeof value === "number" && Number.isInteger(value) && value >= 0 ? value : null;
}

/** The names a list holds: its non-blank texts; a list that is none, or an entry that is no text,
 * leaves what is readable — never a guess. */
export function namesOf(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.filter((name): name is string => typeof name === "string" && name.trim() !== "").map((n) => n.trim());
}

/** "Heating held" as the checks card tells it; `null` where the limit is off (`start_above` is no
 * number) or the entity is missing. */
export interface ValveGuard {
  /** `true` on, `false` off, `null` unavailable, unknown or any other state. */
  held: boolean | null;
  /** What holds heating now, where the entity says it and the page knows it. */
  reason: ValveReason | "outdoor_cutoff" | null;
  /** Whether heating would start now if VT called; `null` where none is said. */
  mayStart: boolean | null;
  start: number;
  stop: number | null;
  sum: number | null;
  /** How many valves count as shut because they cannot be read. */
  notKnown: number | null;
  /** W67: the climate entities whose rooms lift the limits now (`limits_lifted_by`): near freezing
   * and asking for heat. Empty where none does, or where the entity does not say. */
  liftedBy: string[];
}

export function valveGuard(entity: HassEntity | undefined): ValveGuard | null {
  if (!entity || typeof entity.attributes !== "object" || entity.attributes === null) return null;
  const a = entity.attributes;
  const start = limitOf(a.start_above);
  if (start == null) return null;
  const code = valveReason(a.reason);
  return {
    held: entity.state === "on" ? true : entity.state === "off" ? false : null,
    // "Heating held" never gives the relay's opening as its reason; an unknown word is no reason.
    reason:
      code != null && code !== "valves_opening"
        ? code
        : a.reason === "outdoor_cutoff"
          ? "outdoor_cutoff"
          : null,
    mayStart: typeof a.may_start === "boolean" ? a.may_start : null,
    start,
    stop: limitOf(a.stop_below),
    sum: sumOf(a.openings_sum),
    notKnown: countOf(a.openings_not_known),
    liftedBy: [...new Set(namesOf(a.limits_lifted_by))],
  };
}

/** The limit of open valves is on, but "Heating held" cannot be read now: it gives no state, and so
 * none of its figures, before control's first step, after a failed one and while control waits for
 * data. One the user has disabled has no state at all, which tells nothing of the limit. The lock's
 * alarm tells that the limit is on: the plugin has that entity only then. */
export function limitNotKnown(installation: Installation | null | undefined, states: Record<string, HassEntity>): boolean {
  const held = installation?.entities?.heating_held;
  if (!held || !installation?.entities?.[LOCK_ALARM]) return false;
  const state = states[held]?.state;
  return state !== undefined && state !== "on" && state !== "off";
}

/** The lock's names, from the alarm's own entity: only while it is on. */
export interface ValveLock {
  rooms: string[];
  valves: string[];
  circuits: string[];
}

export function valveLock(entity: HassEntity | undefined): ValveLock | null {
  if (entity?.state !== "on" || typeof entity.attributes !== "object" || entity.attributes === null) return null;
  const a = entity.attributes;
  return { rooms: namesOf(a.rooms), valves: namesOf(a.valves), circuits: namesOf(a.circuits) };
}

/** The limit (or, W4, the least pause) holding heating off while VT or a room calls (the Heat
 * call's reason): what it is and the figures the states give, each `null` where they do not. The
 * figures of "too few valves open" only where "Heating held" is on with that very reason and the
 * sum, where it is given, is below the start sum; for the lock, the names of the valves, only
 * where the alarm is on. `null` for any other reason. */
export interface ValvesHeld {
  reason: ValveReason;
  sum: number | null;
  start: number | null;
  valves: string[];
  /** For the lock only, where "Heating held" is on with that reason: how many valves cannot be
   * read. 0 means none does: a plain head that never tells its opening, or a circuit whose way
   * cannot be read. Left out where it is not told. */
  notKnown?: number;
}

export function valvesHeld(
  reason: unknown,
  held: HassEntity | undefined,
  lock: HassEntity | undefined,
): ValvesHeld | null {
  const found = valveReason(reason);
  if (found == null) return null;
  const out: ValvesHeld = { reason: found, sum: null, start: null, valves: [] };
  if (found === "valves_not_known") {
    out.valves = valveLock(lock)?.valves ?? [];
    const guard = valveGuard(held);
    if (guard?.held === true && guard.reason === found && guard.notKnown != null) out.notKnown = guard.notKnown;
    return out;
  }
  // A relay still opening, the least pause, held valves alone, or (W66) rooms too small to heat
  // alone: no figure of the valves is told — "together 0 %" beside an open relay would puzzle.
  if (found !== "valves_too_closed") return out;
  const guard = valveGuard(held);
  if (guard?.held === true && guard.reason === found) {
    // A sum at or above the start sum contradicts "too few open": no figure is told then.
    const contradicts = guard.sum != null && guard.sum >= guard.start;
    if (!contradicts) {
      out.sum = guard.sum;
      out.start = guard.start;
    }
  }
  return out;
}

/** W9: the rooms, by thermostat, with a valve the plugin holds open for the boiler's pump or is
 * closing, for the drawing and the lists alike — never one that calls: it takes heat, whatever
 * another valve of it does —, never one on two circuits: its valve may be on either —, and none
 * while the rooms are not known ("Calling for heat" has no number). The installation is read once,
 * so its `held_open` is as old as the page; the sensor "Valve held open" says it now, by the
 * thermostats (`zones`), or by the rooms' names alone from a plugin without that list: a name may
 * be two thermostats'. `held_open` counts only where that sensor is not there (switched off in
 * Home Assistant), or is on without a list. */
export function roomsHeldOpen(installation: Installation, states: Record<string, HassEntity>): Set<string> {
  const sensor = states[installation.entities?.valve_held ?? ""];
  if (sensor && sensor.state !== "on") return new Set();
  const demand = states[installation.entities?.demand_count ?? ""];
  const count = demand?.state;
  if (typeof count !== "string" || count.trim() === "" || !Number.isFinite(Number(count))) return new Set();
  const calling = demand?.attributes?.calling_zones;

  const ids = sensor?.attributes?.zones;
  const named = sensor?.attributes?.rooms;
  const names = installation.room_names ?? {};
  const rooms = Array.isArray(named) ? new Set(namesOf(named)) : null;
  const isHeld = (zone: { entity_id: string; held_open?: unknown }) => {
    if (Array.isArray(ids)) return ids.includes(zone.entity_id);
    if (rooms) return rooms.has((names[zone.entity_id] ?? zone.entity_id).trim());
    return zone.held_open === true;
  };

  const held = new Set<string>();
  const listed = new Map<string, number>(); // how many circuits list each thermostat
  for (const circuit of Array.isArray(installation.circuits) ? installation.circuits : []) {
    const zones = (Array.isArray(circuit?.zones) ? circuit.zones : []).filter((zone) => typeof zone?.entity_id === "string");
    for (const id of new Set(zones.map((zone) => zone.entity_id))) listed.set(id, (listed.get(id) ?? 0) + 1);
    for (const zone of zones) if (isHeld(zone)) held.add(zone.entity_id);
  }
  return new Set([...held].filter((id) => listed.get(id) === 1 && !(Array.isArray(calling) && calling.includes(id))));
}

/** The alarm `alarm_valves_not_known`'s key. */
export const LOCK_ALARM = "alarm_valves_not_known";
/** W9: the alarm "A held valve did not close". */
export const NOT_CLOSED_ALARM = "alarm_valve_not_closed";

/** Under the lock's alarm: the rooms without heat, the valves and the circuits that cannot be read,
 * as the alarm's own entity names them — one line each, only while it is on; a part that is
 * missing, empty or of the wrong type is left out, never guessed. W9: under "A held valve did not
 * close" likewise its rooms and valves. Empty for any other alarm. */
export function valveLockLines(
  t: (key: string, values?: Record<string, string>) => string,
  states: Record<string, HassEntity>,
  key: string,
  entityId: string | null | undefined,
): string[] {
  if ((key !== LOCK_ALARM && key !== NOT_CLOSED_ALARM) || !entityId) return [];
  const lock = valveLock(states[entityId]);
  if (!lock) return [];
  const lines: [string, string[]][] =
    key === NOT_CLOSED_ALARM
      ? [
          ["checks.valves_lock_rooms", lock.rooms],
          ["checks.valve_not_closed_valves", lock.valves],
        ]
      : [
          ["checks.valves_lock_rooms", lock.rooms],
          ["checks.valves_lock_valves", lock.valves],
          ["checks.valves_lock_circuits", lock.circuits],
        ];
  return lines.filter(([, names]) => names.length).map(([text, names]) => t(text, { names: names.join(", ") }));
}

/** The most names told in one sentence. */
export const NAMES_SHOWN = 3;

/** A list of names for a sentence: the first few, then "and N more". */
export function namesShort(
  t: (key: string, values?: Record<string, string>) => string,
  names: string[],
): string {
  if (names.length <= NAMES_SHOWN) return names.join(", ");
  return t("status.names_more", {
    names: names.slice(0, NAMES_SHOWN).join(", "),
    count: String(names.length - NAMES_SHOWN),
  });
}
