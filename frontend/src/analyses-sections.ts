// The Analyses tab's three sub-tabs (docs/en/development/plans/plan-w63-analyses-tab.md, W63-D1).
// The one chosen is kept while Home Assistant's page is open — the VTherm Dashboard may make a page
// anew each time it is opened —, not in the address: a reload starts at the first.

export const SECTIONS = ["burner", "energy", "diagnostics"] as const;
export type Section = (typeof SECTIONS)[number];

/** The sub-tab `value` names; the first for anything else. */
export function sectionOf(value: unknown): Section {
  return SECTIONS.find((section) => section === value) ?? SECTIONS[0];
}

/** The sub-tab chosen last. */
export const sectionChoice: { section: Section } = { section: SECTIONS[0] };
