// @vitest-environment happy-dom
// W57 (docs/en/development/plans/plan-w57-dashboard-curve.md): the heating curve on the VTherm
// Dashboard's Overview — the page's own curve card, drawn once more with the attributes `plain`
// (no box of its own) and `view-only` (it only shows: no Preview changes, no slider, no handle, no
// dialog, no link to the settings, no `curve/save`) — in the SDK's fake dashboard. The card
// elsewhere is as it was. Wrong, missing and mixed-up input: no curve in the installation, no
// control state, a recorder's read that fails or is malformed, the curve's points refused or
// malformed, the plugin not running, a dropped connection — each a plain message or "—", never
// "NaN" or "undefined", never a crash (an error nobody caught fails the test run itself).
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { createFakeHost } from "@vtherm/dashboard-sdk/testing";
import { afterEach, describe, expect, it } from "vitest";
import { SmartBoilerCurve } from "./curve-card";
import "./dashboard-widgets"; // defines the page's elements, the curve widget's among them
import type { DashboardCurve } from "./dashboard-widgets";
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { CURVE_WIDGET_TAG, PLUGIN_ID } from "./dashboard/tags";
import { localize } from "./localize";
import type { CurveSettings, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

afterEach(() => {
  followUnit(undefined);
  document.body.innerHTML = "";
});

const CONTROL_STATE = "sensor.boiler_control_state";
const CONTROL = "switch.boiler_control";
const PAGE = {
  slope: { min: 0.2, max: 4, step: 0.05, unit: null, value: 1.2 },
  shift: { min: -15, max: 15, step: 0.5, unit: "°C", value: 0 },
};
const CURVE: CurveSettings = {
  slope: 1.2, shift: 0, room: 20, design_outdoor: -15, design_flow: 62, hard_min: 25, hard_max: 70,
  circuit_max: 70, boiler_max: 80, advanced: false, page: PAGE,
};
const MAIN = [[-20, 66], [0, 45], [20, 20]];
const WHERE = { curve_outdoor: 5, target: 40 };

const installationOf = (over: Record<string, unknown> = {}) =>
  ({
    entry_id: "abc",
    title: "Boiler",
    entities: { control_state: CONTROL_STATE, control: CONTROL },
    signals: { flame: "binary_sensor.otgw_flame", outdoor: "sensor.outdoor" },
    boiler: { type: "single", dhw: "none", condensing: true },
    circuits: [],
    weather: null,
    curve: CURVE,
    short_burn_min: 10,
    ...over,
  }) as unknown as Installation;

type Answer = (message: Readonly<Record<string, unknown>>) => unknown;

interface Options {
  /** The plugin's answer to the installation; a function is called at each read (and may throw). */
  installation?: unknown;
  /** What the plugin answers to `vtherm_smart_boiler/curve`. */
  curve?: Answer;
  /** What the recorder answers. */
  history?: Answer;
  language?: string;
  admin?: boolean;
  narrow?: boolean;
  /** Control's state, with its attributes: none leaves the entity out of Home Assistant. */
  state?: [string, Record<string, unknown>] | null;
  connection?: unknown;
}

/** The recorder's last days: control decided "heating" at (outdoor °C, water °C) 1, 2 … hours ago. */
const dots = (...points: [unknown, unknown][]) => () => ({
  [CONTROL_STATE]: points.map(([curve_outdoor, target], i) => ({
    s: "heating",
    a: { curve_outdoor, target },
    lu: Date.now() / 1000 - (i + 1) * 3600,
  })),
});

async function settle(): Promise<void> {
  for (let i = 0; i < 8; i += 1) await new Promise((resolve) => setTimeout(resolve, 0));
}

/** The dashboard's Overview with the plugin's widgets: the curve widget shown, what was asked kept. */
async function shown(options: Options = {}) {
  const host = createFakeHost({ knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  host.registerPlugin(definition);
  host.hass.setLanguage(options.language ?? "en");
  (host.hass as unknown as { user: unknown }).user = { is_admin: options.admin ?? true };
  if (options.connection) (host.hass as unknown as { connection: unknown }).connection = options.connection;
  const state: [string, Record<string, unknown>] | null =
    options.state === undefined ? ["heating", WHERE] : options.state;
  if (state) host.hass.setState(CONTROL_STATE, state[0], state[1]);
  host.hass.setState(CONTROL, "on");
  const asked: Record<string, unknown>[] = [];
  host.hass.setWebSocketHandler((message) => {
    asked.push({ ...message });
    switch (message.type) {
      case "vtherm_smart_boiler/installation":
        if (!("installation" in options)) return installationOf();
        return typeof options.installation === "function" ? options.installation() : options.installation;
      case "vtherm_smart_boiler/curve":
        return options.curve ? options.curve(message) : { points: MAIN, problems: [] };
      case "history/history_during_period":
        return options.history ? options.history(message) : {};
      default:
        throw { code: "unknown_command", message: String(message.type) };
    }
  });
  const entry: PlacedEntry | undefined = host
    .resolved("global_widget")
    .find((one) => (one.contribution as { component: string }).component === CURVE_WIDGET_TAG);
  if (!entry) throw new Error("no curve widget");
  const element = (await host.render(entry, { narrow: options.narrow ?? false })) as unknown as DashboardCurve;
  await settle();
  const root = element.shadowRoot as ShadowRoot;
  const card = root.querySelector("vtherm-smart-boiler-curve") as SmartBoilerCurve | null;
  const inside = (card?.shadowRoot ?? null) as ShadowRoot | null;
  return { host, element, root, card, inside, asked, of: (type: string) => asked.filter((m) => m.type === type) };
}

const flat = (node: Element | ShadowRoot | null | undefined) => (node?.textContent ?? "").replace(/\s+/g, " ").trim();
const NEVER = /NaN|undefined|null|\[object|Infinity/;
const INSTALLATION_READ = "vtherm_smart_boiler/installation";
const CURVE_READ = "vtherm_smart_boiler/curve";
const HISTORY_READ = "history/history_during_period";

/** What a view-only card must not hold, whoever looks at it. */
function onlyShows(inside: ShadowRoot): void {
  expect(inside.querySelectorAll("button")).toHaveLength(0);
  expect(inside.querySelector('input[type="range"]')).toBeNull();
  expect(inside.querySelector(".handle")).toBeNull();
  expect(inside.querySelector("dialog")).toBeNull();
  expect(inside.querySelector("a")).toBeNull();
  expect(inside.querySelector(".preview")).toBeNull();
}

describe("the heating curve widget (W57)", () => {
  it.each(["en", "pl"])(
    "draws the page's own curve card in %s — title, where we are, chart, legend, settings' list — from one installation read",
    async (language) => {
      const { root, card, inside, of } = await shown({ language, history: dots([4, 41], [3, 42], [2, 43]) });
      const t = (key: string) => localize(language, key);
      expect(card).not.toBeNull();
      const body = flat(inside);
      // The card's own heading, once: the widget adds none of its own after it has loaded.
      expect([...(inside as ShadowRoot).querySelectorAll("h3")].map(flat)).toEqual([t("curve.title")]);
      expect(root.querySelector(":scope > h3")).toBeNull();
      expect(body).toContain(t("curve.where"));
      expect(flat(inside?.querySelector(".big"))).toMatch(/5.*→.*40/);
      expect(inside?.querySelector('.plot[role="img"]')).not.toBeNull();
      expect(inside?.querySelector("path.line")?.getAttribute("d")).toMatch(/^M/);
      expect(flat(inside?.querySelector(".legend"))).toContain(t("curve.legend_now"));
      expect(flat(inside?.querySelector(".legend"))).toContain(t("curve.legend_days"));
      expect(inside?.querySelectorAll(".past")).toHaveLength(3);
      const terms = [...(inside?.querySelectorAll("dl dt") ?? [])].map(flat);
      for (const key of ["curve.param.slope", "curve.param.shift", "curve.design_point", "curve.limits"]) {
        expect(terms, key).toContain(t(key));
      }
      expect(flat(inside)).toMatch(/1[.,]2/);
      expect(body).not.toMatch(NEVER);
      // The installation once for the widget (the card is handed it), the curve's points, and the
      // last 7 days once from the recorder.
      expect(of(INSTALLATION_READ)).toHaveLength(1);
      expect(of(CURVE_READ).length).toBeGreaterThanOrEqual(1);
      const reads = of(HISTORY_READ);
      expect(reads).toHaveLength(1);
      expect(reads[0].entity_ids).toContain(CONTROL_STATE);
      const span = Date.parse(String(reads[0].end_time)) - Date.parse(String(reads[0].start_time));
      expect(span).toBe(7 * 86400000);
    },
  );

  it("holds the card with `plain` and `view-only`, and draws no box of its own", async () => {
    const { root, card } = await shown();
    expect(card?.hasAttribute("plain")).toBe(true);
    expect(card?.hasAttribute("view-only")).toBe(true);
    expect(root.querySelector("ha-card")).toBeNull();
    expect(root.querySelector(".card")).toBeNull();
  });

  it("shows its title and a spinner while the installation is read, then the card in place of them", async () => {
    let release: (value: unknown) => void = () => {};
    const waiting = new Promise((done) => (release = done));
    const { root, card, element } = await shown({ installation: waiting });
    expect(card).toBeNull();
    expect(flat(root.querySelector("h3"))).toBe(localize("en", "curve.title"));
    expect(root.querySelector("ha-spinner")).not.toBeNull();
    release(installationOf());
    await settle();
    await (element as unknown as { updateComplete: Promise<unknown> }).updateComplete;
    expect(root.querySelector("ha-spinner")).toBeNull();
    expect(root.querySelector("vtherm-smart-boiler-curve")).not.toBeNull();
  });

  it("takes a narrow dashboard as well, and says the curve in a card of the same marks", async () => {
    const { card, inside } = await shown({ narrow: true });
    expect(card?.hasAttribute("view-only")).toBe(true);
    expect(inside?.querySelector("path.line")).not.toBeNull();
  });
});

describe("the widget only shows (W57-D2)", () => {
  it.each([
    ["an administrator", true],
    ["another user", false],
  ])("has no button, slider, handle, dialog or link for %s, and sends nothing to change the curve", async (_who, admin) => {
    const { inside, asked } = await shown({ admin });
    onlyShows(inside as ShadowRoot);
    expect(flat(inside)).not.toContain(localize("en", "curve.preview"));
    expect(flat(inside)).not.toContain(localize("en", "curve.open_settings"));
    expect(flat(inside)).not.toContain(localize("en", "curve.admin_only"));
    expect(asked.map((m) => m.type)).not.toContain("vtherm_smart_boiler/curve/save");
    // Every curve read is the saved curve's: none carries a draft's values.
    for (const message of asked.filter((m) => m.type === CURVE_READ)) {
      expect(Object.keys(message), JSON.stringify(message)).not.toContain("slope");
      expect(Object.keys(message)).not.toContain("shift");
    }
  });

  it("stays so for a curve the plugin names a mixing circuit on, and where control is off", async () => {
    const floor = {
      id: "circuit_2", name: "Floor", control: "mixing_valve", fixed_temperature: null, max_flow: 45, needed: null,
      zones: [{ entity_id: "climate.bath", emitter: "underfloor" }],
      mixing_target: "curve", mixing_slope: 0.5, mixing_shift: 0, mixing_drive: "position",
    };
    const page = { ...PAGE, "mixing_slope.circuit_2": { ...PAGE.slope, value: 0.5 }, "mixing_shift.circuit_2": { ...PAGE.shift } };
    const installation = installationOf({ circuits: [floor], curve: { ...CURVE, page } });
    for (const state of [["heating", WHERE], ["disabled", {}]] as [string, Record<string, unknown>][]) {
      const { inside, asked } = await shown({ installation, state });
      onlyShows(inside as ShadowRoot);
      expect(inside?.querySelector(".which")).toBeNull();
      expect(asked.map((m) => m.type)).not.toContain("vtherm_smart_boiler/curve/save");
    }
  });
});

describe("the curve card elsewhere is as before (W57)", () => {
  async function plainCard(attributes: string[] = []) {
    const hostHass = {
      language: "en",
      locale: { language: "en" },
      user: { is_admin: true },
      states: { [CONTROL_STATE]: { entity_id: CONTROL_STATE, state: "heating", attributes: WHERE } },
      callWS: async (message: Record<string, unknown>) =>
        message.type === CURVE_READ ? { points: MAIN, problems: [] } : {},
      callService: () => undefined,
    } as unknown as HomeAssistant;
    const element = new SmartBoilerCurve();
    for (const name of attributes) element.setAttribute(name, "");
    element.hass = hostHass;
    element.installation = installationOf();
    document.body.append(element);
    await settle();
    return { element, root: element.shadowRoot as ShadowRoot };
  }

  it("keeps its box, its Preview changes, and its link to the settings, without the attributes", async () => {
    const { element, root } = await plainCard();
    expect(element.hasAttribute("plain")).toBe(false);
    expect(element.hasAttribute("view-only")).toBe(false);
    expect(root.querySelector(".card")).not.toBeNull();
    const preview = [...root.querySelectorAll("button")].find((b) => flat(b) === localize("en", "curve.preview"));
    expect(preview).toBeDefined();
    expect(flat(root.querySelector("a.settings"))).toBe(localize("en", "curve.open_settings"));
    preview?.click();
    await settle();
    expect(root.querySelectorAll('input[type="range"]').length).toBeGreaterThanOrEqual(2);
    expect(root.querySelector(".handle")).not.toBeNull();
    expect(root.querySelector("dialog")).not.toBeNull();
  });

  it("with `plain` alone keeps its controls: `view-only` is what takes them away", async () => {
    const { root } = await plainCard(["plain"]);
    expect([...root.querySelectorAll("button")].map(flat)).toContain(localize("en", "curve.preview"));
    expect(root.querySelector("a.settings")).not.toBeNull();
  });

  it("with `view-only` set takes the controls away, and brings them back where it is removed", async () => {
    const { element, root } = await plainCard(["view-only"]);
    onlyShows(root);
    element.removeAttribute("view-only");
    await settle();
    expect(root.querySelector("button")).not.toBeNull();
    expect(root.querySelector("a.settings")).not.toBeNull();
  });
});

describe("wrong, missing and mixed-up input of the curve widget (W57)", () => {
  /** What every case must leave: nothing to change the curve, no raw value in the words. */
  function plain(inside: ShadowRoot | null): void {
    expect(inside).not.toBeNull();
    onlyShows(inside as ShadowRoot);
    expect(flat(inside)).not.toMatch(NEVER);
    for (const dot of inside?.querySelectorAll(".past, .now") ?? []) {
      expect(dot.getAttribute("style"), "a mark placed nowhere").not.toMatch(NEVER);
    }
    for (const path of inside?.querySelectorAll("path") ?? []) expect(path.getAttribute("d") ?? "").not.toMatch(NEVER);
  }

  it("says there is no curve where the installation has none", async () => {
    for (const curve of [undefined, null]) {
      const { inside, of } = await shown({ installation: installationOf({ curve }) });
      expect(flat(inside)).toContain(localize("en", "curve.no_curve"));
      expect(inside?.querySelector("path.line")).toBeNull();
      plain(inside);
      expect(of("vtherm_smart_boiler/curve/save")).toHaveLength(0);
    }
  });

  it.each([
    ["no control_state entity named", { installation: installationOf({ entities: { control: CONTROL } }) }],
    ["a control state Home Assistant does not hold", { state: null }],
    ["a control state unavailable", { state: ["unavailable", {}] as [string, Record<string, unknown>] }],
    ["its attributes not numbers", { state: ["heating", { curve_outdoor: "abc", target: Number.NaN }] as [string, Record<string, unknown>] }],
    ["its attributes empty", { state: ["heating", { curve_outdoor: null, target: null }] as [string, Record<string, unknown>] }],
    ["one of the two attributes only", { state: ["heating", { curve_outdoor: 5 }] as [string, Record<string, unknown>] }],
  ])("says no water is decided, no mark and no dots, for %s", async (_name, options: Options) => {
    const { inside, of } = await shown(options);
    expect(flat(inside)).toContain(localize("en", "curve.where_none"));
    expect(inside?.querySelector(".now")).toBeNull();
    expect(inside?.querySelector('[role="alert"]')).toBeNull();
    expect(inside?.querySelector("path.line")?.getAttribute("d")).toMatch(/^M/); // the curve itself is still there
    plain(inside);
    // The recorder is asked only where control's state is named: nothing to look for without it.
    expect(of(HISTORY_READ)).toHaveLength(options.installation ? 0 : 1);
  });

  it.each([
    ["fails", () => { throw { code: "unknown_error", message: "recorder boom" }; }],
    ["is not there", () => { throw { code: "not_found", message: "Unknown command." }; }],
    ["answers nothing", () => null],
    ["answers text", () => "history"],
    ["answers a list", () => []],
    ["answers states that are no list", () => ({ [CONTROL_STATE]: "heating" })],
    ["answers states with no time", () => ({ [CONTROL_STATE]: [{ s: "heating", a: WHERE }, { s: "heating" }] })],
    ["answers times that are no numbers", () => ({ [CONTROL_STATE]: [{ s: "heating", a: WHERE, lu: "soon" }, { s: "heating", a: WHERE, lu: null }] })],
    ["answers attributes that are no numbers", dots(["cold", 40], [5, "hot"], [Number.NaN, Number.NaN], [null, null])],
    ["answers dots far past ±40 °C", dots([900, 40], [-900, 40])],
  ])("draws no dot and no error where the recorder %s", async (_name, history: Answer) => {
    const { inside } = await shown({ history });
    expect(inside?.querySelector('[role="alert"]')).toBeNull();
    // A state with no readable time still holds a real decision (outdoor, water): its dot may be
    // drawn, at a real place (`plain` holds that no mark is placed at "NaN"); any other is not.
    if (!/with no time|times that are no numbers/.test(_name)) expect(inside?.querySelectorAll(".past")).toHaveLength(0);
    expect(inside?.querySelector("path.line")?.getAttribute("d")).toMatch(/^M/);
    expect(flat(inside)).toContain(localize("en", "curve.where"));
    plain(inside);
  });

  it("answers the plugin's refusal of the curve with its words, and draws no line of it", async () => {
    const { inside } = await shown({ curve: () => { throw { code: "unknown_error", message: "curve boom" }; } });
    expect(flat(inside?.querySelector('[role="alert"]'))).toBe(localize("en", "curve.loading_error", { message: "curve boom" }));
    expect(inside?.querySelector("path.line")?.getAttribute("d") ?? "").toBe("");
    plain(inside);
  });

  it.each([
    ["no points", { points: [], problems: [] }],
    ["one point", { points: [[0, 45]], problems: [] }],
    ["points that are no list", { points: "line", problems: [] }],
    ["points missing", { problems: [] }],
    ["points that are no pairs", { points: [[1], [2, 3, 4], "x", null, 5], problems: [] }],
    ["points that are no numbers", { points: [["a", 1], [2, "b"], [Number.NaN, 5], [3, Number.POSITIVE_INFINITY]], problems: [] }],
    ["points where the outdoor goes the wrong way", { points: [[20, 20], [0, 45], [-20, 66]], problems: [] }],
    ["an answer that is nothing", null],
    ["an answer that is text", "points"],
  ])("draws no broken line and no raw value where the plugin gives %s", async (_name, answer: unknown) => {
    const { inside } = await shown({ curve: () => answer });
    plain(inside);
    expect(flat(inside)).toContain(localize("en", "curve.where"));
    // With no point to draw at all, it says so in the page's words; else there is no alert.
    const drawn = /one point|wrong way/.test(_name);
    expect(flat(inside?.querySelector('[role="alert"]'))).toBe(
      drawn ? "" : localize("en", "curve.loading_error", { message: localize("en", "panel.incomplete_answer") }),
    );
  });

  it("says Smart Boiler is not running where the plugin does not run, and holds no card", async () => {
    const { root, card, of } = await shown({
      installation: () => {
        throw { code: "not_running", message: "Smart Boiler is not running" };
      },
    });
    expect(card).toBeNull();
    expect(flat(root)).toContain(localize("en", "panel.not_running"));
    expect(of(CURVE_READ)).toHaveLength(0);
    expect(of(HISTORY_READ)).toHaveLength(0);
  });

  it.each([
    ["nothing", null],
    ["text", "installation"],
    ["an empty answer", {}],
    ["no entities", { signals: {}, boiler: {}, circuits: [] }],
    ["circuits that are no list", { entities: {}, signals: {}, boiler: {}, circuits: "main" }],
  ])("tells an installation that is %s as an error, and holds no card", async (_name, installation: unknown) => {
    const { root, card, of } = await shown({ installation });
    expect(card).toBeNull();
    expect(root.querySelector('[role="alert"]')).not.toBeNull();
    expect(flat(root)).not.toMatch(NEVER);
    expect(of(CURVE_READ)).toHaveLength(0);
    expect(of("vtherm_smart_boiler/curve/save")).toHaveLength(0);
  });

  describe("a dropped connection", () => {
    const connection = () => ({
      listeners: [] as Array<() => void>,
      addEventListener(_event: string, listener: () => void) {
        this.listeners.push(listener);
      },
      removeEventListener(_event: string, listener: () => void) {
        const at = this.listeners.indexOf(listener);
        if (at >= 0) this.listeners.splice(at, 1);
      },
      ready() {
        this.listeners.slice().forEach((listener) => listener());
      },
    });
    const lost = { code: 3, message: "Connection lost" };

    it("keeps the card, says it is reconnecting, shows no error, and reads the curve again once, as it is back", async () => {
      const link = connection();
      let attempts = 0;
      const { inside, of } = await shown({
        connection: link,
        curve: () => {
          attempts += 1;
          if (attempts === 1) throw lost;
          return { points: MAIN, problems: [] };
        },
      });
      expect(flat(inside)).toContain(localize("en", "panel.reconnecting"));
      expect(inside?.querySelector('[role="alert"]')).toBeNull();
      expect(flat(inside)).not.toMatch(NEVER);
      link.ready();
      await settle();
      expect(attempts).toBe(2);
      expect(flat(inside)).not.toContain(localize("en", "panel.reconnecting"));
      expect(inside?.querySelector("path.line")?.getAttribute("d")).toMatch(/^M/);
      expect(of("vtherm_smart_boiler/curve/save")).toHaveLength(0);
    });

    it("says the widget is reconnecting where the installation's read is the one dropped, and no error", async () => {
      const link = connection();
      let attempts = 0;
      const { root, card, element } = await shown({
        connection: link,
        installation: () => {
          attempts += 1;
          if (attempts === 1) throw lost;
          return installationOf();
        },
      });
      // The widgets wait with their title and a spinner (as the alarms' does), not with an error.
      expect(card).toBeNull();
      expect(flat(root)).toContain(localize("en", "panel.loading"));
      expect(root.querySelector('[role="alert"]')).toBeNull();
      link.ready();
      await settle();
      await (element as unknown as { updateComplete: Promise<unknown> }).updateComplete;
      expect(attempts).toBe(2);
      expect(root.querySelector("vtherm-smart-boiler-curve")).not.toBeNull();
      expect(flat(root)).not.toMatch(NEVER);
    });
  });
});
