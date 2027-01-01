// W67 (docs/en/development/plans/plan-w67-limits-near-freezing.md, "The form", "Places a menu item
// needs"): the journal looks a changed field's label up in the options flow's steps. The new tab
// "Rooms and limits" is one of them, or a change of the rooms it lists would read as a bare key.
// Written from the plan, not from the code.
import { describe, expect, it } from "vitest";
import en from "../../custom_components/vtherm_smart_boiler/translations/en.json";
import pl from "../../custom_components/vtherm_smart_boiler/translations/pl.json";
import { OPTION_STEPS, fieldName } from "./journal";

const STEP = "room_limits";
const FIELDS = ["valve_guard_small_rooms", "valve_guard_frost_rooms", "valve_guard_frost_kept"];

type Tree = { options: { step: Record<string, { data?: Record<string, string> }> } };

describe("the journal's list of the options flow's steps", () => {
  it("has the tab 'Rooms and limits', right after the control mode", () => {
    const steps: readonly string[] = OPTION_STEPS;
    expect(steps).toContain(STEP);
    expect(steps.indexOf(STEP)).toBe(steps.indexOf("mode") + 1);
  });

  it("names no step twice, and every step it names is a step of the options flow in both languages", () => {
    expect(new Set(OPTION_STEPS).size).toBe(OPTION_STEPS.length);
    for (const tree of [en, pl] as unknown as Tree[]) {
      for (const step of OPTION_STEPS) expect(Object.keys(tree.options.step), step).toContain(step);
    }
  });

  it("finds each of the tab's keys' labels in the step, in both languages, and no other step has them", () => {
    for (const tree of [en, pl] as unknown as Tree[]) {
      const data = tree.options.step[STEP].data ?? {};
      for (const key of FIELDS) {
        expect(typeof data[key], key).toBe("string");
        expect(data[key], key).not.toBe("");
      }
      for (const step of OPTION_STEPS as readonly string[]) {
        if (step === STEP) continue;
        for (const key of [FIELDS[1], FIELDS[2]]) expect(tree.options.step[step].data?.[key], `${step}.${key}`).toBeUndefined();
      }
    }
  });

  it("says a changed list of rooms by the label of the tab's field, never the bare key", () => {
    const labels = (en as unknown as Tree).options.step[STEP].data ?? {};
    const name = fieldName("control.valve_guard_frost_kept", (section) => (section === "control" ? "Control" : null), (key) => labels[key] ?? "");
    expect(name).toBe(`Control · ${labels.valve_guard_frost_kept}`);
    expect(name).not.toMatch(/valve_guard|_/);
    // A key no step has reads as its words, underscores as spaces, as for any other key.
    expect(fieldName("control.valve_guard_gremlins", () => null, () => "")).toBe("control · valve guard gremlins");
  });
});
