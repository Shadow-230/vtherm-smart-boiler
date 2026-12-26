// The setpoint the boiler was sent, beside the curve's water, on the dashboard's Boiler now, and why
// the two differ (the owner, 2026-12-26: the curve's 45.6 °C stood there alone while the boiler's
// water was far cooler). From **Control flow setpoint**'s `requested` — the value last written, not
// the one the device confirms — and Control state's `heating_on`, `target` and `reasons`. A reason is
// told only where those say it; a wrong or missing value tells nothing, never a guess. Now only: the
// recorder keeps none of them. Pure.
import { formatDifference, formatTemperature } from "./format";
import { secondCircuitNow } from "./second-circuit";
import type { HassEntity, Installation } from "./types";
import { attributeCelsius } from "./units";

/** Control runs in these states, and only then is the value written still its own. */
const RUNS = ["heating", "idle", "fallback", "boiler_fault"];

/** Under it the two waters read as one, K. */
const SAME_K = 0.5;

/** Control's reasons that set its target apart from the curve sensor's water: that sensor already
 * holds the lowest and the highest water and the boiler's maximum, so those explain nothing here. */
const APART = ["limit_circuit_need", "mixing_only", "comfort_correction", "limit_circuit_max"];

/** A need only raises the target and a maximum only lowers it: the curve's sensor may have moved
 * past the target since control last decided, and then neither explains the difference. */
function explains(code: string, target: number, curve: number): boolean {
  if (code === "limit_circuit_need") return target > curve;
  if (code === "limit_circuit_max") return target < curve;
  return true;
}

/** The circuit the boiler mixes heats, the first circuit being off: in any state of control. */
function secondHeats(control: HassEntity): boolean {
  const phase = secondCircuitNow(control)?.phase;
  return control.attributes.heating_on === false && (phase === "waiting" || phase === "heating");
}

export interface SentSetpoint {
  /** The setpoint last sent to the boiler, °C. */
  value: number;
  /** Why it is not the curve's water, by part; empty where they agree or the reason is not known. */
  why: (
    | { kind: "off" }
    | { kind: "ramp"; target: number }
    | { kind: "reason"; code: string }
  )[];
}

type Words = (key: string, values?: Record<string, string>) => string;

const apart = (a: number, b: number) => Math.abs(a - b) >= SAME_K;

/** The setpoint sent now and why it differs from `curve` (the curve's water now, °C); `null` where
 * control does not run or stopped writing, where nothing was sent, or where the circuit the boiler
 * mixes heats alone (the first circuit's setpoint is not the boiler's water then). */
export function sentSetpoint(
  setpoint: HassEntity | undefined,
  control: HassEntity | undefined,
  curve: number | null,
): SentSetpoint | null {
  if (!setpoint || setpoint.state === "unavailable" || !control || !RUNS.includes(control.state)) return null;
  const a = control.attributes;
  if (a.writes_stopped === true || secondHeats(control)) return null;
  // A check of whether the boiler follows asks once for warmer water: that is what was sent, while
  // `requested` stays control's own. The status line above tells of the check.
  const probed = a.setpoint_probe === "raised";
  const written = probed ? a.setpoint_probe_value : setpoint.attributes.requested;
  const value = typeof written === "number" ? attributeCelsius(written) : null;
  if (value == null) return null;
  const why: SentSetpoint["why"] = [];
  if (probed || curve == null || !apart(value, curve)) return { value, why };
  if (a.heating_on === false) return { value, why: [{ kind: "off" }] };
  const target = typeof a.target === "number" ? attributeCelsius(a.target) : null;
  const reasons: unknown[] = Array.isArray(a.reasons) ? a.reasons : [];
  if (target != null && reasons.includes("ramp")) why.push({ kind: "ramp", target });
  if (target != null && apart(target, curve)) {
    for (const code of APART) if (reasons.includes(code) && explains(code, target, curve)) why.push({ kind: "reason", code });
  }
  return { value, why };
}

/** Why, in words; "" where there is nothing to tell. `reasonText`: the plugin's own text of a
 * control reason, empty where it is not to be had. */
export function sentWhyText(
  t: Words,
  sent: SentSetpoint,
  curve: Installation["curve"] | undefined,
  language: string,
  reasonText: (code: string) => string,
): string {
  const rate = curve?.ramp_k_per_min;
  return sent.why
    .map((part) => {
      if (part.kind === "off") return t("sent_setpoint.off");
      if (part.kind === "reason") {
        const text = reasonText(part.code);
        return text && `${text}.`;
      }
      const target = formatTemperature(part.target, language);
      // W55: on its way down with a rate of its own set, the pace may be that one or the ramp's.
      const fall = curve?.fall_k_per_min;
      const ownFall = typeof fall === "number" && Number.isFinite(fall) && fall > 0 && sent.value > part.target;
      return !ownFall && typeof rate === "number" && Number.isFinite(rate) && rate > 0
        ? t("sent_setpoint.ramp", { target, rate: formatDifference(rate, language) })
        : t("sent_setpoint.ramp_plain", { target });
    })
    .filter(Boolean)
    .join(" ");
}
