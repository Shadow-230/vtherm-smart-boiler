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
