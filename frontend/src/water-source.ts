// Whose water the boiler gives now (docs/en/development/plans/plan-w32-water-by-callers.md, R8): the
// circuits whose need sets the boiler's water, their rooms, and whether these call, called last, or
// nobody calls — from Control state's `water_basis`, `water_groups`, `water_rooms` and
// `water_unknown_rooms`. The plugin decides everything; this reads and checks what it says, so a
// wrong, missing or contradictory value shows nothing, never a guess. Pure.
import { circuitName } from "./circuit-name";
import type { HassEntity, Installation } from "./types";

/** Why a circuit sets the boiler's water (`core/water_source.py`, `WaterBasis`). */
export const WATER_BASES = ["calling", "held", "nobody"] as const;
export type WaterBasis = (typeof WATER_BASES)[number];

/** The group of the main curve (`core/water_source.py`, `MAIN_GROUP`). */
export const MAIN_GROUP = "main";

/** The group of a circuit with water of its own: its id — but for one whose id is the main curve's
 * group (the settings' first circuit), which gets a name of its own (`core/controller.py`,
 * `circuit_group`). */
export function circuitGroup(id: string): string {
  return id === MAIN_GROUP ? `circuit:${MAIN_GROUP}` : id;
}

/** W32: the group of the floor rooms that share a straight circuit and have water of their own
 * (`control_config.py`, `floor_group`). */
export function floorGroup(id: string): string {
  return `${id}:floor`;
}

export interface WaterSource {
  basis: WaterBasis;
  /** The circuits' ids, `MAIN_GROUP` for the main curve; none for "nobody". */
  groups: string[];
  /** Their rooms, by thermostat: calling now, or — held — those that called last. */
  rooms: string[];
  /** The rooms of which VT gives nothing now, whatever their circuit. */
  unknownRooms: string[];
}

type Words = (key: string, values?: Record<string, string>) => string;

/** A list of ids, else `null`. */
function idList(value: unknown): string[] | null {
  return Array.isArray(value) && value.every((item) => typeof item === "string" && item !== "")
    ? [...new Set(value as string[])]
    : null;
}

/** Whose water the boiler gives, from Control state; `null` where it does not say — no mixing
 * valve, control not setting the water, an older plugin, a past moment (the recorder does not keep
 * it) —, and where a value is of a wrong type or contradicts the others. The `zone` command's
 * `water_source` holds the same attributes, read here too. */
export function waterSource(controlState: Pick<HassEntity, "attributes"> | undefined): WaterSource | null {
  const a = controlState?.attributes;
  const basis = WATER_BASES.find((code) => code === a?.water_basis);
  const groups = idList(a?.water_groups);
  const rooms = idList(a?.water_rooms);
  const unknownRooms = idList(a?.water_unknown_rooms);
  if (!basis || !groups || !rooms || !unknownRooms) return null;
  // Somebody holds the water exactly where a circuit is named, and only then has it rooms.
  if ((basis === "nobody") !== (groups.length === 0) || (basis === "nobody" && rooms.length > 0)) return null;
  return { basis, groups, rooms, unknownRooms };
}

/** The names the texts use, by id: each circuit as the page names it — its floor rooms with water
 * of their own as its underfloor —, each room as the plugin names it. An id without a name stands
 * as it is. */
export function waterSourceNames(installation: Installation, t: Words): Record<string, string> {
  return {
    ...installation.room_names,
    ...Object.fromEntries(
      installation.circuits.flatMap((circuit) => {
        const name = circuitName(circuit.name, t);
        const named: [string, string][] = [[circuitGroup(circuit.id), name]];
        // Only a circuit fed straight from the boiler has such floor rooms.
        if (circuit.control === "unmixed_shared") {
          named.push([floorGroup(circuit.id), t("water_source.floor", { name })]);
        }
        return named;
      }),
    ),
  };
}

/** Whose water the boiler gives, in words: the circuits — the main curve told as such — with the
 * rooms that call, or called last; nobody; and each room of which VT gives nothing. Two
 * thermostats of one room name it once. Without names the ids stand. `alone`: where the circuit the
 * boiler mixes itself heats alone (`secondAloneText`), its sentence stands in place of "nobody". */
export function waterSourceText(
  t: Words,
  source: WaterSource,
  names: Record<string, string> | null | undefined,
  alone?: string | null,
): string {
  const name = (id: string) => names?.[id] ?? id;
  const listed = (ids: string[]) => [...new Set(ids.map(name))].join(", ");
  const groups = source.groups.map((id) => (id === MAIN_GROUP ? t("water_source.main") : name(id))).join(", ");
  const rooms = listed(source.rooms);
  const key = (): string => {
    if (source.basis === "nobody") return "nobody";
    if (source.basis === "held") return rooms ? "held" : "held_no_rooms";
    // No room calls: the circuit's own request. A room not known now holds nothing.
    return rooms ? "calling" : "calling_itself";
  };
  const text = (source.basis === "nobody" ? alone : null) || t(`water_source.${key()}`, { groups, rooms });
  return source.unknownRooms.length
    ? `${text} ${t("water_source.unknown_rooms", { rooms: listed(source.unknownRooms) })}`
    : text;
}
