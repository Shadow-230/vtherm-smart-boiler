// I22.3: the hot-water tile's "Heat hot water now" as a request — what it draws from the plugin's
// answers, the button disabled while a request is on, a refusal's reason, and why the setpoint's
// form is not shown, beside the other actions too. Without a browser: Lit's server build stands in
// for the DOM; what the tile would draw is read from its templates, a boolean as its word.
import { afterAll, afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { HassEntity, HomeAssistant, Installation } from "./types";

const NOW = Date.UTC(2026, 11, 8, 14, 40);
const ASKED = NOW / 1000 - 300;

interface Template {
  strings: readonly string[];
  values: readonly unknown[];
}

/** The text and markup a template would draw: its parts and the texts, booleans and templates
 * in it. */
function drawn(value: unknown): string {
  if (Array.isArray(value)) return value.map(drawn).join("");
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") return String(value);
  const template = value as Template | null;
  if (template && Array.isArray(template.strings) && Array.isArray(template.values)) {
    return template.strings.map((part, i) => part + (i < template.values.length ? drawn(template.values[i]) : "")).join("");
  }
  return "";
}

function entity(entity_id: string, state: string, attributes: Record<string, unknown> = {}): HassEntity {
  const changed = new Date(NOW - 3600_000).toISOString();
  return { entity_id, state, attributes, last_changed: changed, last_updated: changed };
}

const INSTALLATION = {
  entry_id: "e1",
  title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true, dhw_priority: true },
  circuits: [],
  signals: { dhw_active: "binary_sensor.dhw", dhw_setpoint: "sensor.dhw_setpoint" },
  hot_water_controls: { dhw_setpoint_control: "number.dhw_setpoint", dhw_enable_control: "switch.dhw" },
  weather: null,
  entities: {},
  curve: null,
  short_burn_min: 10,
} as unknown as Installation;

const STATES: Record<string, HassEntity> = {
  "binary_sensor.dhw": entity("binary_sensor.dhw", "off"),
  "sensor.dhw_setpoint": entity("sensor.dhw_setpoint", "55"),
  "number.dhw_setpoint": entity("number.dhw_setpoint", "55", { min: 40, max: 65, step: 1, friendly_name: "DHW setpoint" }),
  "switch.dhw": entity("switch.dhw", "on"),
};

const REQUEST = { available: true, on: false, asked_at: null, until: null, limit_s: 300, refusal: null, last: null };

type Tile = Record<string, unknown> & { render(): unknown };

/** Home Assistant in UTC, the profile on the server's zone; each command answered by `answers`
 * (a function: thrown errors are the command's refusal). */
function hassWith(answers: Record<string, unknown>, states = STATES, admin = true) {
  const sent: Record<string, unknown>[] = [];
  const services: unknown[][] = [];
  const hass = {
    language: "en",
    locale: { language: "en", time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    states,
    user: { is_admin: admin },
    callWS: async (message: Record<string, unknown>) => {
      sent.push(message);
      const answer = answers[message.type as string];
      if (typeof answer === "function") return (answer as () => unknown)();
      if (answer === undefined) throw { code: "unknown_command", message: "Unknown command." };
      return answer;
    },
    callService: async (...args: unknown[]) => void services.push(args),
  } as unknown as HomeAssistant;
  return { hass, sent, services };
}

async function tile(
  answers: Record<string, unknown>,
  options: { states?: Record<string, HassEntity>; admin?: boolean; installation?: Installation } = {},
) {
  const module = (await import("./hot-water-card")) as unknown as Record<string, new () => Tile>;
  const made = new module.SmartBoilerHotWater();
  const { hass, sent, services } = hassWith(answers, options.states ?? STATES, options.admin ?? true);
  made.hass = hass;
  made.installation = options.installation ?? INSTALLATION;
  await (made.askRequest as () => Promise<void>).call(made);
  return { made, sent, services, out: () => drawn(made.render()) };
}

const REQUEST_CMD = "vtherm_smart_boiler/hot_water_request";
const START_CMD = "vtherm_smart_boiler/hot_water_request/start";

/** The request's button as drawn: its markup from the button up to its text. */
function button(out: string): string {
  const at = out.indexOf("Heat hot water now");
  return out.slice(out.lastIndexOf("<button", at), at);
}

beforeAll(() => {
  vi.stubGlobal("window", globalThis);
});

afterAll(() => void vi.unstubAllGlobals());

beforeEach(() => void vi.spyOn(Date, "now").mockReturnValue(NOW));
afterEach(() => void vi.restoreAllMocks());

describe("the hot-water tile's request (I22.3)", () => {
  it("offers the button where the plugin offers a request, with what a press does", async () => {
    const { out } = await tile({ [REQUEST_CMD]: REQUEST });
    expect(button(out())).toContain("?disabled=false");
    expect(out()).toContain("Asks your own automation to heat the water.");
    expect(out()).toContain("after 5 minutes");
    expect(out()).not.toContain("Heat now asked");
  });

  it("asks through the plugin's command, and shows the request on with the button disabled", async () => {
    const on = { ...REQUEST, on: true, asked_at: ASKED, until: ASKED + 300, refusal: "already_on" };
    const { made, sent, services, out } = await tile({ [REQUEST_CMD]: REQUEST, [START_CMD]: { refused: null, ...on } });
    await (made.askHotWater as () => Promise<void>).call(made);
    expect(sent.map((m) => m.type)).toEqual([REQUEST_CMD, START_CMD]);
    expect(services).toEqual([]); // nothing of the user's is run, nothing written
    expect(button(out())).toContain("?disabled=true");
    expect(out()).toContain("Heat now asked at 14:35: waiting for the boiler to start heating hot water, at most 5 minutes.");
    expect(out()).not.toContain("A request is on already."); // the line says it already
    expect(made.error).toBe("");
  });

  it("tells a refusal of a press in its words, and keeps the button off while the boiler charges", async () => {
    const charging = { ...REQUEST, refusal: "charging" };
    const { made, out } = await tile({ [REQUEST_CMD]: REQUEST, [START_CMD]: { refused: "charging", ...charging } });
    await (made.askHotWater as () => Promise<void>).call(made);
    expect(made.error).toBe("The boiler is heating hot water already.");
    expect(button(out())).toContain("?disabled=true");
    expect(out()).toContain('role="alert">The boiler is heating hot water already.');
  });

  it("tells a refusal the page does not know by its code", async () => {
    const { made } = await tile({ [REQUEST_CMD]: REQUEST, [START_CMD]: { refused: "brand_new", ...REQUEST } });
    await (made.askHotWater as () => Promise<void>).call(made);
    expect(made.error).toBe("The plugin refused it (brand_new).");
  });

  it("tells a press Home Assistant refused — not an administrator, the plugin not running", async () => {
    const refuse = () => {
      throw { code: "unauthorized", message: "Unauthorized" };
    };
    const { made, out } = await tile({ [REQUEST_CMD]: REQUEST, [START_CMD]: refuse });
    await (made.askHotWater as () => Promise<void>).call(made);
    expect(made.error).toContain("Home Assistant refused it");
    expect(made.asking).toBe(false);
    expect(button(out())).toContain("?disabled=false");
  });

  it("does not offer the button with an older plugin, none running, or an answer of another shape", async () => {
    const notRunning = () => {
      throw { code: "not_running", message: "Not running" };
    };
    for (const answer of [undefined, notRunning, null, "garbage", { available: "yes" }]) {
      const { out } = await tile({ [REQUEST_CMD]: answer });
      expect(out()).not.toContain("Heat hot water now");
      expect(out()).toContain("Hot water on/off"); // the other actions stay
    }
  });

  it("says when the charge it brought began, or that none began within the limit", async () => {
    const last = (outcome: string, charge_at: number | null) => ({
      ...REQUEST,
      last: { asked_at: ASKED, ended_at: ASKED + 60, outcome, charge_at },
    });
    const started = await tile({ [REQUEST_CMD]: last("charge_started", ASKED + 60) });
    expect(started.out()).toContain("Heat now asked at 14:35: the boiler started heating hot water at 14:36.");
    started.made.charges = { ongoing: { start: ASKED + 60 } };
    expect(started.out()).toContain("Heat now asked at 14:35: heating hot water since 14:36.");
    const none = await tile({ [REQUEST_CMD]: last("no_charge", null) });
    expect(none.out()).toContain("did not start heating hot water within 5 minutes");
    expect(none.out()).toContain('class="warning" role="status"');
    const stopped = await tile({ [REQUEST_CMD]: last("cut_by_stop", null) });
    expect(stopped.out()).toContain("cut short as Home Assistant or the plugin stopped");
  });

  it("says nothing of the request while a moment of the day is shown", async () => {
    const on = { ...REQUEST, on: true, asked_at: ASKED, until: ASKED + 300 };
    const { made, out } = await tile({ [REQUEST_CMD]: on });
    made.replay = true;
    expect(out()).not.toContain("Heat now asked");
    expect(out()).not.toContain("Heat hot water now");
  });

  it("never runs a script or button of the user's, even where an older plugin names one", async () => {
    const older = {
      ...INSTALLATION,
      hot_water_controls: { ...INSTALLATION.hot_water_controls, dhw_heat_now: "script.heat" },
    } as Installation;
    const { out } = await tile({ [REQUEST_CMD]: undefined }, { installation: older });
    expect(out()).not.toContain("Heat hot water now");
    expect(out()).not.toContain("script.heat");
  });
});

describe("the hot-water tile says why the setpoint's form is not shown (I22.3)", () => {
  const without = (id: string | undefined) =>
    ({
      ...INSTALLATION,
      hot_water_controls: { dhw_enable_control: "switch.dhw", ...(id ? { dhw_setpoint_control: id } : {}) },
    }) as Installation;

  it("shows the form where the entity can be changed, and says nothing of it", async () => {
    const { out } = await tile({ [REQUEST_CMD]: REQUEST });
    expect(out()).toContain("Change the setpoint");
    expect(out()).not.toContain('class="muted small why"');
  });

  it("says no entity is picked, beside the other actions", async () => {
    const { out } = await tile({ [REQUEST_CMD]: REQUEST }, { installation: without(undefined) });
    expect(out()).not.toContain("Change the setpoint");
    expect(out()).toContain("No entity to change the setpoint is picked in the settings (Hot water)");
    expect(out()).toContain("Hot water on/off");
    expect(out()).toContain("Heat hot water now");
  });

  it("says the entity is unavailable, or not in Home Assistant", async () => {
    const states = { ...STATES, "number.dhw_setpoint": entity("number.dhw_setpoint", "unavailable", { min: 40, max: 65 }) };
    const { out } = await tile({ [REQUEST_CMD]: REQUEST }, { states });
    expect(out()).toContain("Your setpoint entity number.dhw_setpoint is unavailable");
    const gone = await tile({ [REQUEST_CMD]: REQUEST }, { installation: without("number.renamed") });
    expect(gone.out()).toContain("Your setpoint entity number.renamed is unavailable");
  });

  it("says the entity gives no range", async () => {
    const states = { ...STATES, "number.dhw_setpoint": entity("number.dhw_setpoint", "55", { friendly_name: "DHW setpoint" }) };
    const { out } = await tile({ [REQUEST_CMD]: REQUEST }, { states });
    expect(out()).toContain("Your setpoint entity DHW setpoint gives no range to set it in");
  });

  it("says why where nothing else can be done, to anyone", async () => {
    const alone = { ...INSTALLATION, hot_water_controls: {} } as Installation;
    for (const admin of [true, false]) {
      const { out } = await tile({ [REQUEST_CMD]: undefined }, { installation: alone, admin });
      expect(out()).toContain("No entity to change the setpoint is picked");
      expect(out()).not.toContain("Only an administrator");
    }
  });

  it("tells someone not an administrator that only one can, with why the form is not shown", async () => {
    const { out } = await tile({ [REQUEST_CMD]: REQUEST }, { installation: without(undefined), admin: false });
    expect(out()).toContain("Only an administrator can change it.");
    expect(out()).toContain("No entity to change the setpoint is picked");
    expect(out()).not.toContain("<button");
  });
});
