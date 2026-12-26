// The setpoint sent beside the curve's water (`sent-setpoint.ts`): the value last written while
// control runs, why it differs, and nothing told from wrong, missing or mixed-up input.
import { afterEach, describe, expect, it } from "vitest";
import { localize } from "./localize";
import { sentSetpoint, sentWhyText } from "./sent-setpoint";
import type { HassEntity, Installation } from "./types";
import { followUnit } from "./units";

const entity = (state: string, attributes: Record<string, unknown> = {}) =>
  ({ entity_id: "sensor.x", state, attributes }) as unknown as HassEntity;
const setpoint = (requested: unknown, state = "unknown") => entity(state, { requested });
const control = (over: Record<string, unknown> = {}, state = "heating") =>
  entity(state, { heating_on: true, target: 45.6, reasons: ["outdoor_sensor", "demand"], ...over });
const RAMP = { reasons: ["outdoor_sensor", "demand", "ramp"] };

function words(sent: ReturnType<typeof sentSetpoint>, rate: unknown = 1, reason = (code: string) => `<${code}>`): string {
  if (!sent) throw new Error("nothing sent");
  const curve = { ramp_k_per_min: rate } as unknown as Installation["curve"];
  return sentWhyText((key, values) => localize("en", key, values), sent, curve, "en", reason);
}

afterEach(() => followUnit(undefined));

describe("the setpoint sent", () => {
  it("is the value last written, with no reason where it is the curve's water", () => {
    expect(sentSetpoint(setpoint(45.6), control(), 45.6)).toEqual({ value: 45.6, why: [] });
    // Under half a kelvin the two read as one, the ramp's last step included.
    expect(sentSetpoint(setpoint(45.2), control(RAMP), 45.6)?.why).toEqual([]);
    expect(sentSetpoint(setpoint(33), control(RAMP), null)).toEqual({ value: 33, why: [] });
  });

  it("says the ramp with its target and pace, only where control names it", () => {
    const sent = sentSetpoint(setpoint(33), control(RAMP), 45.6);
    expect(sent).toEqual({ value: 33, why: [{ kind: "ramp", target: 45.6 }] });
    expect(words(sent)).toBe("The setpoint moves to 45.6 °C step by step, at most 1.0 °C a minute.");
    for (const rate of [null, 0, -1, NaN, "1"]) {
      expect(words(sent, rate)).toBe("The setpoint moves to 45.6 °C step by step.");
    }
    expect(sentSetpoint(setpoint(33), control(), 45.6)?.why).toEqual([]);
  });

  it("says heating is off, and nothing of the ramp then", () => {
    const sent = sentSetpoint(setpoint(10), control({ ...RAMP, heating_on: false }, "idle"), 45.6);
    expect(words(sent)).toBe("Heating is off now: the boiler is not called to heat.");
  });

  it("gives control's own reason where its target is not the curve's water", () => {
    const need = control({ target: 50, reasons: ["demand", "limit_circuit_need", "limit_hard_max", "ramp"] });
    const sent = sentSetpoint(setpoint(47), need, 45.6);
    expect(words(sent)).toBe("The setpoint moves to 50.0 °C step by step, at most 1.0 °C a minute. <limit_circuit_need>.");
    // The plugin's texts not loaded: the ramp alone, never a code.
    expect(words(sent, 1, () => "")).toBe("The setpoint moves to 50.0 °C step by step, at most 1.0 °C a minute.");
    // The target is the curve's: the reason explains nothing.
    expect(sentSetpoint(setpoint(40), control({ reasons: ["limit_circuit_need"] }), 45.6)?.why).toEqual([]);
  });

  it("is not shown while control does not run, stopped writing or is not known", () => {
    for (const state of ["disabled", "not_allowed", "handed_back", "waiting_data", "unavailable", "unknown", ""]) {
      expect(sentSetpoint(setpoint(33), control({}, state), 45.6)).toBeNull();
    }
    expect(sentSetpoint(setpoint(33), control({ writes_stopped: true }), 45.6)).toBeNull();
    expect(sentSetpoint(setpoint(33), undefined, 45.6)).toBeNull();
    expect(sentSetpoint(undefined, control(), 45.6)).toBeNull();
    expect(sentSetpoint(setpoint(33, "unavailable"), control(), 45.6)).toBeNull();
  });

  it("is not shown where the circuit the boiler mixes heats alone", () => {
    const alone = control({
      heating_on: false,
      water_basis: "nobody",
      water_groups: [],
      water_rooms: [],
      water_unknown_rooms: [],
      second_circuit: { circuit: "2", phase: "heating", target: 32 },
    });
    expect(sentSetpoint(setpoint(33), alone, 45.6)).toBeNull();
    // With no outdoor temperature control says "fallback".
    expect(sentSetpoint(setpoint(33), entity("fallback", alone.attributes), 45.6)).toBeNull();
  });

  it("names a circuit's need or maximum only where it moves the water that way", () => {
    const why = (target: number, code: string) =>
      sentSetpoint(setpoint(target), control({ target, reasons: [code] }), 45)?.why;
    expect(why(50, "limit_circuit_need")).toEqual([{ kind: "reason", code: "limit_circuit_need" }]);
    expect(why(40, "limit_circuit_need")).toEqual([]);
    expect(why(40, "limit_circuit_max")).toEqual([{ kind: "reason", code: "limit_circuit_max" }]);
    expect(why(50, "limit_circuit_max")).toEqual([]);
  });

  it("shows the warmer water a check asks for while it runs, or nothing where it is not told", () => {
    const probe = (value: unknown, phase = "raised") => control({ ...RAMP, setpoint_probe: phase, setpoint_probe_value: value });
    expect(sentSetpoint(setpoint(33), probe(37), 45.6)).toEqual({ value: 37, why: [] });
    for (const wrong of [null, undefined, "37", NaN]) expect(sentSetpoint(setpoint(33), probe(wrong), 45.6)).toBeNull();
    expect(sentSetpoint(setpoint(33), probe(37, "returning"), 45.6)?.value).toBe(33);
  });

  it("tells nothing from a wrong value", () => {
    for (const wrong of [null, undefined, NaN, Infinity, "33", true, [33]]) {
      expect(sentSetpoint(setpoint(wrong), control(), 45.6)).toBeNull();
      expect(sentSetpoint(setpoint(33), control({ ...RAMP, target: wrong }), 45.6)?.why).toEqual([]);
    }
    for (const wrong of [null, "ramp", 5, { ramp: true }]) {
      expect(sentSetpoint(setpoint(33), control({ reasons: wrong }), 45.6)?.why).toEqual([]);
    }
  });

  it("reads and shows Home Assistant's own unit", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } } as never);
    const sent = sentSetpoint(setpoint(91.4), control({ ...RAMP, target: 114.8 }), 46);
    expect(sent?.value).toBeCloseTo(33);
    expect(words(sent)).toBe("The setpoint moves to 114.8 °F step by step, at most 1.8 °F a minute.");
  });
});

// W55, "The fall's own rate": with the fall's rate set, a setpoint above its target is falling at that
// rate, not the ramp's: the text names no rate then. In any other case the ramp's rate is named.
describe("the setpoint sent with the fall's own rate", () => {
  const PLAIN = "The setpoint moves to 45.6 °C step by step.";
  const NAMED = "The setpoint moves to 45.6 °C step by step, at most 1.0 °C a minute.";

  function wordsWith(sent: ReturnType<typeof sentSetpoint>, fall: unknown, rate: unknown = 1): string {
    if (!sent) throw new Error("nothing sent");
    const curve = { ramp_k_per_min: rate, fall_k_per_min: fall } as unknown as Installation["curve"];
    return sentWhyText((key, values) => localize("en", key, values), sent, curve, "en", (code) => `<${code}>`);
  }
  const falling = () => sentSetpoint(setpoint(47), control(RAMP), 45.6); // above its target
  const rising = () => sentSetpoint(setpoint(33), control(RAMP), 45.6); // below it

  it("names no rate in a fall while the fall's rate is set", () => {
    for (const fall of [0.1, 1, 4, 10]) expect(wordsWith(falling(), fall)).toBe(PLAIN);
  });

  it("names the ramp's rate in a rise, whatever the fall's rate is", () => {
    for (const fall of [0.1, 4, 10, null, undefined]) expect(wordsWith(rising(), fall)).toBe(NAMED);
  });

  it("names the ramp's rate in a fall where the fall's rate is empty", () => {
    expect(wordsWith(falling(), null)).toBe(NAMED);
    expect(wordsWith(falling(), undefined)).toBe(NAMED);
  });

  it("takes a fall's rate that is no positive number for none", () => {
    for (const wrong of [0, -1, NaN, Infinity, "4", true, [4], {}]) expect(wordsWith(falling(), wrong)).toBe(NAMED);
  });

  it("names no rate where the ramp's own is missing or wrong, the fall's rate or not", () => {
    for (const rate of [null, 0, -1, NaN, "1"]) {
      expect(wordsWith(falling(), 4, rate)).toBe(PLAIN);
      expect(wordsWith(falling(), null, rate)).toBe(PLAIN);
      expect(wordsWith(rising(), 4, rate)).toBe(PLAIN);
    }
  });

  it("still gives control's own reason beside it", () => {
    const need = control({ target: 50, reasons: ["demand", "limit_circuit_need", "ramp"] });
    const sent = sentSetpoint(setpoint(52), need, 45.6);
    expect(wordsWith(sent, 4)).toBe("The setpoint moves to 50.0 °C step by step. <limit_circuit_need>.");
  });

  it("compares in Home Assistant's own unit as it does without the fall", () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } } as never);
    const sent = sentSetpoint(setpoint(122), control({ ...RAMP, target: 114.8 }), 46); // 50 °C above 46 °C
    expect(wordsWith(sent, 4)).toBe("The setpoint moves to 114.8 °F step by step.");
    const low = sentSetpoint(setpoint(91.4), control({ ...RAMP, target: 114.8 }), 46); // 33 °C below it
    expect(wordsWith(low, 4)).toBe("The setpoint moves to 114.8 °F step by step, at most 1.8 °F a minute.");
  });
});
