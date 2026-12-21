// A dense day for the Overview's chart (docs/en/development/plans/plan-i27-overview-chart.md, I27.8): the
// recorder's history of the boiler's water, its hot water and its work, as Home Assistant's
// `history/history_during_period` answers it — for any window, so it follows the page's clock
// (E2E_CLOCK) and its time ranges. Invented and deterministic: no real installation's data.
//
// Unlike the other fixtures here, which keep what the plugin's commands answer, this one is
// worked out on each read: a day of readings every minute is too large to keep, and the window
// asked moves with the clock. What a day holds, by the hour of the browser's own clock:
// - VT calls for heat 01:30–03:00, 05:00–10:36 and 11:12–23:00; its helper is unavailable for
//   3 minutes at 09:00 (VT reloading);
// - while it calls, heating burns of 10–30 minutes with pauses of 4–10 minutes — about 40 a day,
//   none started in a call's last 10 minutes; a charge cuts one short —, the flow rising to about
//   48 °C (2 K above the setpoint the plugin asks), the return about 8 K below it; between burns
//   the water cools, slowly once VT stops calling;
// - three hot-water charges, at 06:36, 13:12 and 19:24, until the tank reaches 48 °C (about 20
//   minutes each), the flow near 63 °C; the tank cools between them and by the draws at 07:00,
//   12:30, 17:30 and 20:30, between 42 and 48 °C, its setpoint 47 °C;
// - the setpoint the plugin asks (its control setpoint) while VT calls, 43.5–48.5 °C by the hour,
//   unknown while it does not;
// - the boiler's link down 03:40–03:52: every one of its sensors unavailable; the tank's sensor
//   unknown 16:05–16:25.
// Each entity's first state is the one at the window's start, with its attributes, as Home
// Assistant gives it (`include_start_time_state`); after it, only changes, as the recorder keeps
// them. The same window gives the same answer.

const STEP_S = 60;
/** Simulated before the window, so the water and the tank are settled at its start. */
const WARM_UP_S = 6 * 3600;
/** The hours VT calls for heat: [from, to). */
const CALLS = [
  [1.5, 3.0],
  [5.0, 10.6],
  [11.2, 23.0],
];
/** VT's helper unavailable (VT reloading). */
const CALL_UNAVAILABLE = [9.0, 9.05];
/** The hours a hot-water charge starts. */
const CHARGES = [6.6, 13.2, 19.4];
/** Hot water drawn from the tank: the hour, the K it loses. */
const DRAWS = [
  [7.0, 2.5],
  [12.5, 1.0],
  [17.5, 2.5],
  [20.5, 2.5],
];
/** The boiler's link down: all its sensors unavailable. */
const LINK_DOWN = [3.67, 3.87];
/** The tank's sensor unknown. */
const TANK_UNKNOWN = [16.08, 16.42];
const TANK_LOW = 42;
const TANK_FULL = 48;
const TANK_SETPOINT = 47;

/** The roles this day gives, each a series of recorded states. */
export const ROLES = [
  "flow",
  "return",
  "tank",
  "tank_setpoint",
  "flame",
  "ch",
  "dhw",
  "modulation",
  "demand",
  "called",
  "setpoint",
];

/** Numbers in [0, 1), the same for the same seed (mulberry32). */
function random(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The hour of the day of a time (s), on the browser's own clock. */
function hourOf(t) {
  const d = new Date(t * 1000);
  return d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600;
}

const within = (hour, [from, to]) => hour >= from && hour < to;

/** Whether `mark` (an hour) was passed from one step's hour to the next's, across midnight too. */
function passed(before, now, mark) {
  return before <= now ? before < mark && mark <= now : mark > before || mark <= now;
}

/** A value one step nearer its target, as water warms or cools (`tau` in minutes). */
function toward(value, target, tau) {
  return value + (target - value) * (1 - Math.exp(-STEP_S / 60 / tau));
}

const ATTRIBUTES = {
  flow: { unit_of_measurement: "°C", device_class: "temperature", state_class: "measurement" },
  return: { unit_of_measurement: "°C", device_class: "temperature", state_class: "measurement" },
  tank: { unit_of_measurement: "°C", device_class: "temperature", state_class: "measurement" },
  tank_setpoint: { unit_of_measurement: "°C", device_class: "temperature" },
  modulation: { unit_of_measurement: "%", state_class: "measurement" },
  setpoint: { unit_of_measurement: "°C" },
};

/**
 * The day's history for the window from `start` to `end` (s): each role's recorded states, as
 * `{ s, a?, lu }`. Without hot water (`hotWater: false`) the tank and its setpoint are left out;
 * the boiler still charges a tank it does not measure.
 */
export function chartDay({ start, end, hotWater = true, seed = 27 }) {
  const next = random(seed);
  const noise = (amplitude) => (next() * 2 - 1) * amplitude;
  const out = Object.fromEntries(ROLES.map((role) => [role, []]));
  const before = {};
  let opened = false;
  const put = (role, state, t) => {
    if (t < start) {
      before[role] = state;
      return;
    }
    if (!opened) {
      // The window's first states: each entity as it was at its start.
      opened = true;
      for (const [r, s] of Object.entries(before)) {
        out[r].push(ATTRIBUTES[r] ? { s, a: ATTRIBUTES[r], lu: start } : { s, lu: start });
      }
    }
    const series = out[role];
    if (series.length && series[series.length - 1].s === state) return;
    series.push(series.length || !ATTRIBUTES[role] ? { s: state, lu: t } : { s: state, a: ATTRIBUTES[role], lu: t });
  };

  let flow = 26;
  let ret = 24;
  let tank = 45;
  let mode = "idle"; // "idle", "ch" (a heating burn) or "dhw" (a hot-water charge)
  let left = 0; // minutes left of a heating burn
  let into = 0; // minutes into the burn or charge
  let pause = 0; // minutes left of the pause after one
  const from = Math.floor((start - WARM_UP_S) / STEP_S) * STEP_S;
  for (let t = from; t <= end; t += STEP_S) {
    const hour = hourOf(t);
    const last = hourOf(t - STEP_S);
    const calling = CALLS.some((range) => within(hour, range));
    // The setpoint the plugin asks while VT calls: higher in the cold early morning.
    const setpoint = Math.round((46 + 2.5 * Math.cos((2 * Math.PI * (hour - 6)) / 24)) * 2) / 2;

    // The tank: its standing loss, the draws, a charge at its hours.
    tank -= 0.005;
    for (const [mark, drop] of DRAWS) if (passed(last, hour, mark)) tank -= drop;
    if (mode !== "dhw" && CHARGES.some((mark) => passed(last, hour, mark))) {
      mode = "dhw";
      into = 0;
    }
    if (mode === "dhw") {
      into += 1;
      tank += flow > tank + 5 ? 0.27 : 0.05;
      if (tank >= TANK_FULL) {
        tank = TANK_FULL;
        mode = "idle";
        pause = 3 + Math.floor(next() * 4);
      }
    } else if (mode === "ch") {
      into += 1;
      left -= 1;
      if (left <= 0 || !calling) {
        mode = "idle";
        pause = 4 + Math.floor(next() * 7);
      }
    } else {
      pause -= 1;
      // A burn starts while VT calls, not in its last 10 minutes.
      const stillCalling = CALLS.some((range) => within(hourOf(t + 600), range));
      if (calling && stillCalling && pause <= 0) {
        mode = "ch";
        left = 10 + Math.floor(next() * 21);
        into = 0;
      }
    }
    tank = Math.min(TANK_FULL, Math.max(TANK_LOW, tank));

    // The water: warmed by a burn towards its target, cooled between burns, slowly once VT stops.
    if (mode === "ch") {
      flow = toward(flow, setpoint + 2, 5);
      ret = toward(ret, flow - 7.5, 2);
    } else if (mode === "dhw") {
      flow = toward(flow, 63.5, 4);
      ret = toward(ret, flow - 10, 3);
    } else if (calling) {
      flow = toward(flow, 30, 10);
      ret = toward(ret, flow - 2, 5);
    } else {
      flow = toward(flow, 22, 40);
      ret = toward(ret, flow - 1, 20);
    }
    const modulation =
      mode === "ch" ? 25 + 37 * Math.exp(-into / 6) + noise(2) : mode === "dhw" ? 92 + noise(3) : 0;

    const down = within(hour, LINK_DOWN);
    const boiler = (value) => (down ? "unavailable" : value);
    put("flow", boiler((flow + noise(0.15)).toFixed(1)), t);
    put("return", boiler((ret + noise(0.1)).toFixed(1)), t);
    put("tank", boiler(within(hour, TANK_UNKNOWN) ? "unknown" : tank.toFixed(1)), t);
    put("tank_setpoint", boiler(String(TANK_SETPOINT)), t);
    put("flame", boiler(mode === "idle" ? "off" : "on"), t);
    put("ch", boiler(mode === "ch" ? "on" : "off"), t);
    put("dhw", boiler(mode === "dhw" ? "on" : "off"), t);
    put("modulation", boiler(String(Math.round(Math.max(0, modulation)))), t);
    put("demand", within(hour, CALL_UNAVAILABLE) ? "unavailable" : calling ? "on" : "off", t);
    put("called", calling ? "on" : "off", t);
    put("setpoint", calling ? setpoint.toFixed(1) : "unknown", t);
  }
  if (!hotWater) {
    delete out.tank;
    delete out.tank_setpoint;
  }
  return out;
}
