// F36 (the owner, 2026-12-11): a circuit is shown by the name its user gave it in the settings —
// a circuit named "Dom" is "Dom" on every view —, never by a label the page makes up. Pure.

/** A circuit as its settings name it: the name its user gave it; a circuit given none is named by
 * its number in the settings ("1"), shown "Circuit 1" as the settings' menu and the drawing show
 * it. */
export function circuitName(name: string, t: (key: string, values?: Record<string, string>) => string): string {
  return /^\d+$/.test(name) ? t("schematic.circuit_number", { number: name }) : name;
}
