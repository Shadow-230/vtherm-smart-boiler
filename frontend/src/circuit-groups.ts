// W32, step 11 (docs/en/development/plans/plan-w32-water-by-callers.md, R8): what water each circuit
// was answered to take — the main curve's, a curve of its own, a fixed temperature —, that of the
// floor rooms sharing it, and whether the boiler's water is set or held for it now. The choices are
// the settings' (`mixing.ts`), whose water it is Control state's (`water-source.ts`); this only
// brings the two together for the circuits' list and the drawing. A value of a wrong type says
// nothing: its line is left out, never guessed. Pure.
import { isMixing, mixingSettings, ownWaterSettings, settingWords, waterChoice, type WaterOf } from "./mixing";
import type { CircuitInfo, Installation } from "./types";
import { MAIN_GROUP, circuitGroup, floorGroup, type WaterSource } from "./water-source";

type Words = (key: string, values?: Record<string, string>) => string;

const onOwn = (choice: string | null) => choice === "own_curve" || choice === "fixed";

/** Whether the rooms of a circuit fed straight from the boiler, or behind a fixed valve, take the
 * main curve's water: so they were answered, or nobody was asked yet. Any other circuit, on the
 * main curve too, is named by itself. */
function onMainCurve(circuit: CircuitInfo): boolean {
  if (circuit.control !== "unmixed_shared" && circuit.control !== "passive_fixed") return false;
  return circuit.water_choice == null || waterChoice(circuit, "water") === "main_curve";
}

/** The floor rooms left on the main curve while their straight circuit has water of its own. */
function floorOnMainCurve(circuit: CircuitInfo): boolean {
  return onOwn(waterChoice(circuit, "water")) && waterChoice(circuit, "floor") === "main_curve";
}

/** Whether anyone in the house has water beyond the main curve's rooms': a mixing valve the plugin
 * runs, or — where control sets the water at all (`curve`) — a circuit or its floor rooms with
 * water of their own, or one answered that is named by itself (another automation's, or one the
 * boiler mixes). Without any, no list tells what a circuit's water is. */
export function severalWaters(installation: Installation): boolean {
  return installation.circuits.some((circuit) => {
    if (isMixing(circuit)) return true;
    if (!installation.curve) return false;
    const choice = waterChoice(circuit, "water");
    const byItself = circuit.control === "separate" || circuit.control === "through_boiler";
    return onOwn(choice) || onOwn(waterChoice(circuit, "floor")) || (byItself && choice != null);
  });
}

/** What a circuit's water follows, and that of its floor rooms where it is another, in words;
 * `null` for what the settings do not say. `main`: the main curve's words. Nothing in a house
 * where everyone shares the main curve. */
export function circuitSettings(
  circuit: CircuitInfo,
  installation: Installation,
  main: string | null,
  language: string,
  t: Words,
): { water: string | null; floor: string | null } {
  if (!severalWaters(installation)) return { water: null, floor: null };
  if (isMixing(circuit)) return { water: settingWords(mixingSettings(circuit), language, t), floor: null };
  // One the user did not answer is on the main curve; with several straight circuits it is not
  // known which water it needs (control waits for the answer).
  const straight = installation.circuits.filter((other) => other.control === "unmixed_shared").length;
  const open = circuit.control === "unmixed_shared" && circuit.water_choice == null && straight > 1;
  const byMain = waterChoice(circuit, "water") === "main_curve" || (onMainCurve(circuit) && !open);
  const own = (of: WaterOf) =>
    installation.curve ? settingWords(ownWaterSettings(circuit, of), language, t) : null;
  const floor = floorOnMainCurve(circuit) ? main : own("floor");
  return {
    water: byMain ? main : own("water"),
    floor: floor == null ? null : t("water_source.floor_setting", { setting: floor }),
  };
}

/** Whether the boiler's water is set for a circuit now — a call sets it — or held for it after the
 * last call; `of`: for the whole circuit, or for its floor rooms alone. */
export interface CircuitWaterNow {
  basis: "calling" | "held";
  of: WaterOf;
}

/** For whom of a circuit the boiler's water is now; `null` where it is for none of it, for nobody,
 * or Control state does not say. The main curve's water is that of each circuit on it. */
export function circuitWaterNow(circuit: CircuitInfo, source: WaterSource | null): CircuitWaterNow | null {
  if (!source || source.basis === "nobody") return null;
  const { basis, groups } = source;
  const main = groups.includes(MAIN_GROUP);
  if (groups.includes(circuitGroup(circuit.id)) || (main && onMainCurve(circuit) && circuit.zones.length > 0)) {
    return { basis, of: "water" };
  }
  const floor = circuit.control === "unmixed_shared" && groups.includes(floorGroup(circuit.id));
  return floor || (main && floorOnMainCurve(circuit)) ? { basis, of: "floor" } : null;
}

/** The same in words: whole, and in a few for the drawing. Set and held are different words. */
export function waterNowWords(now: CircuitWaterNow, t: Words): { text: string; brief: string } {
  const key = `${now.basis}${now.of === "floor" ? "_floor" : ""}`;
  return { text: t(`water_source.set_${key}`), brief: t(`water_source.brief_${key}`) };
}
