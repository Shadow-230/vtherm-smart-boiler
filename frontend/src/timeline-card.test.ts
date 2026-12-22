// @vitest-environment happy-dom
// The Overview's chart in three charts on one time axis (docs/en/development/plans/
// plan-i27-overview-chart.md, I27.1–I27.8): which charts are drawn for the entities picked, the legends'
// values at the moment and their toggles, the lanes' states, the hour marks and "now", °F — and
// wrong, missing and mixed-up readings (CLAUDE.md, the input boundary). The slices' and the axis'
// own math is tested with `chart-slices.ts`; here the card's use of it. happy-dom lays nothing
// out: the plot's width is given, as the card measures it in a browser.
import { afterEach, describe, expect, it } from "vitest";
import { fittedAxis, hourMarks } from "./chart-slices";
import { localize } from "./localize";
import { HOUR_MS, clock, dayLabel, type History, type Sample } from "./timeline";
import { HOT_WATER_HEIGHT, MARK_GAP_PX, SmartBoilerTimeline, WATER_HEIGHT, axisOptions, hourMarkLabel } from "./timeline-card";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

const FROM = Date.UTC(2026, 11, 8, 10, 0);
const TO = FROM + 24 * HOUR_MS;
const MIN = 60000;

/** The plot's width on a phone (390 px, less the page's and the card's padding and the
 * temperatures' axis) and on a desktop (1280 px). */
const PHONE = 290;
const DESKTOP = 1180;

const INSTALLATION = {
  entry_id: "e",
  title: "Boiler",
  boiler: { type: "single_tank", dhw: "storage", condensing: true },
  circuits: [],
  signals: {
    flow: "sensor.flow",
    return: "sensor.return",
    flame: "binary_sensor.flame",
    ch_active: "binary_sensor.ch",
    dhw_active: "binary_sensor.dhw_active",
    dhw_temperature: "sensor.tank",
    dhw_setpoint: "sensor.tank_setpoint",
  },
  heat_demand: "input_boolean.vt_boiler",
  weather: null,
  entities: { control_state: "sensor.control_state", control_setpoint: "sensor.control_setpoint" },
  curve: null,
  short_burn_min: 10,
} as unknown as Installation;

const s = (t: number, state: string, attributes: Record<string, unknown> = { unit_of_measurement: "°C" }): Sample => ({
  t,
  state,
  attributes,
});

const HISTORY: History = {
  "sensor.flow": [
    s(FROM - 10 * MIN, "40"),
    s(FROM + 60 * MIN, "60"),
    s(FROM + 70 * MIN, "45"),
    s(FROM + 5 * HOUR_MS, "unavailable"),
    s(FROM + 6 * HOUR_MS, "50"),
  ],
  "sensor.return": [s(FROM - 10 * MIN, "35"), s(FROM + 6 * HOUR_MS, "38")],
  "sensor.control_setpoint": [s(FROM - HOUR_MS, "45"), s(FROM + 3 * HOUR_MS, "48")],
  "sensor.tank": [s(FROM - HOUR_MS, "47")],
  "sensor.tank_setpoint": [s(FROM - HOUR_MS, "50")],
  "binary_sensor.flame": [s(FROM - HOUR_MS, "off", {}), s(FROM + 60 * MIN, "on", {}), s(FROM + 80 * MIN, "off", {})],
  "binary_sensor.ch": [s(FROM - HOUR_MS, "off", {})],
  "binary_sensor.dhw_active": [s(FROM - HOUR_MS, "off", {}), s(FROM + 2 * HOUR_MS, "on", {}), s(FROM + 150 * MIN, "off", {})],
  "input_boolean.vt_boiler": [s(FROM - HOUR_MS, "on", {})],
};

const hass = (language = "en"): HomeAssistant =>
  ({
    language,
    locale: { language, time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    states: {},
  }) as unknown as HomeAssistant;

type Card = SmartBoilerTimeline;

async function shown(over: Partial<Record<keyof Card, unknown>> = {}): Promise<Card> {
  const card = new SmartBoilerTimeline();
  Object.assign(card, {
    hass: hass(),
    installation: INSTALLATION,
    history: HISTORY,
    from: FROM,
    to: TO,
    at: null,
    status: "ready",
    live: true,
    plotWidth: PHONE,
    ...over,
  });
  document.body.append(card);
  await card.updateComplete;
  return card;
}

const root = (card: Card) => card.shadowRoot as ShadowRoot;
const all = (card: Card, selector: string) => [...root(card).querySelectorAll<HTMLElement>(selector)];
const text = (element: Element | null | undefined) => (element?.textContent ?? "").replace(/\s+/g, " ").trim();
const charts = (card: Card) => all(card, "[data-chart]").map((e) => e.dataset.chart);
const series = (card: Card, chart: string) => all(card, `[data-chart="${chart}"] [data-series]`).map((e) => e.dataset.series);
const entry = (card: Card, key: string) => root(card).querySelector<HTMLButtonElement>(`[data-series="${key}"]`) as HTMLButtonElement;
const valueOf = (card: Card, key: string) => text(entry(card, key).querySelector(".value"));
const yLabels = (card: Card, chart: string) => all(card, `[data-chart="${chart}"] .yaxis span`).map((e) => Number(e.textContent));

afterEach(() => {
  document.body.innerHTML = "";
  followUnit({ config: { unit_system: { temperature: "°C" } } });
});

describe("the three charts (I27.1)", () => {
  it("draw the boiler's water, hot water and the boiler's work, one under the other, on one time axis", async () => {
    const card = await shown();
    expect(charts(card)).toEqual(["water", "hot-water", "work"]);
    expect(series(card, "water")).toEqual(["flow", "return", "setpoint"]);
    expect(series(card, "hot-water")).toEqual(["tank", "tank-setpoint"]);
    expect(all(card, '[data-chart="work"] [data-lane]').map((e) => e.dataset.lane)).toEqual(["demand", "flame", "ch", "dhw"]);
    // One time axis and one scrubber for all three; the moment's time above the first only.
    expect(all(card, ".xaxis")).toHaveLength(1);
    expect(all(card, "input.scrub")).toHaveLength(1);
    expect(all(card, ".time")).toHaveLength(1);
    // The moment's time stands just above the first chart, so its time heads the legends' values.
    expect(all(card, '.charts > .moment-row + [data-chart="water"]')).toHaveLength(1);
    // The plots are drawn at the plot's width, in px.
    expect(all(card, '[data-chart="water"] svg')[0].getAttribute("viewBox")).toBe(`0 0 ${PHONE} ${WATER_HEIGHT}`);
    expect(all(card, '[data-chart="hot-water"] svg')[0].getAttribute("viewBox")).toBe(`0 0 ${PHONE} ${HOT_WATER_HEIGHT}`);
  });

  it("leave out a chart whose entities are not picked, the moment's time above the first left", async () => {
    const { dhw_temperature: _t, dhw_setpoint: _s, ...noTank } = INSTALLATION.signals;
    let card = await shown({ installation: { ...INSTALLATION, signals: noTank } });
    expect(charts(card)).toEqual(["water", "work"]);

    // No flow nor return, and the plugin asked for no water in the window (control off).
    const { flow: _f, return: _r, ...noWater } = INSTALLATION.signals;
    const history = { ...HISTORY, "sensor.control_setpoint": [s(FROM - HOUR_MS, "unknown")] };
    card = await shown({ installation: { ...INSTALLATION, signals: noWater }, history });
    expect(charts(card)).toEqual(["hot-water", "work"]);
    expect(all(card, '.charts > .moment-row + [data-chart="hot-water"]')).toHaveLength(1);

    // No lane's entity: no boiler's work.
    const temperaturesOnly = {
      ...INSTALLATION,
      heat_demand: null,
      signals: { flow: "sensor.flow", return: "sensor.return" },
    };
    card = await shown({ installation: temperaturesOnly });
    expect(charts(card)).toEqual(["water"]);
    expect(all(card, "[data-lane]")).toHaveLength(0);
    // Without hot water's lane, no charges shaded and no key for them.
    expect(all(card, "rect.charge")).toHaveLength(0);
    expect(all(card, ".key")).toHaveLength(0);
  });

  it("say there is no history where the window holds nothing, or has no length", async () => {
    for (const over of [{ history: {} }, { history: null }, { to: FROM }]) {
      const card = await shown(over);
      expect(charts(card)).toEqual([]);
      expect(text(root(card).querySelector("p.muted"))).toBe(localize("en", "timeline.no_history"));
      card.remove();
    }
  });

  it("shade hot water's charges on the boiler's water, with their key", async () => {
    const card = await shown();
    const charges = all(card, '[data-chart="water"] rect.charge');
    expect(charges).toHaveLength(1);
    // 02:00 to 02:30 into the window, at the plot's width.
    expect(Number(charges[0].getAttribute("x"))).toBeCloseTo((2 / 24) * PHONE, 0);
    expect(Number(charges[0].getAttribute("height"))).toBe(WATER_HEIGHT);
    expect(text(root(card).querySelector('[data-chart="water"] .key'))).toBe("heating hot water");
  });
});

describe("the moment and the legends (I27.5)", () => {
  it("show each line's value at the moment, its time above the first chart, its line through all three", async () => {
    const at = FROM + 65 * MIN; // 11:05: flow 60, the flame on
    const card = await shown({ at });
    expect(valueOf(card, "flow")).toBe("60.0 °C");
    expect(valueOf(card, "return")).toBe("35.0 °C");
    expect(valueOf(card, "setpoint")).toBe("45.0 °C");
    expect(valueOf(card, "tank")).toBe("47.0 °C");
    expect(valueOf(card, "tank-setpoint")).toBe("50.0 °C");
    expect(text(root(card).querySelector(".time"))).toBe("11:05");
    const lines = all(card, "[data-moment]");
    expect(lines.map((line) => line.closest("[data-chart]")?.getAttribute("data-chart"))).toEqual(["water", "hot-water", "work"]);
    const left = ((65 * MIN) / (24 * HOUR_MS)) * 100;
    for (const line of lines) expect(parseFloat(line.style.left)).toBeCloseTo(left, 2);
    // The lanes' states at the moment, at their right end.
    const states = all(card, "[data-lane]").map((lane) => [lane.dataset.lane, text(lane.querySelector(".lane-now"))]);
    expect(states).toEqual([["demand", "on"], ["flame", "on"], ["ch", "off"], ["dhw", "off"]]);
    // In Polish: the setpoint is "zadana".
    card.hass = hass("pl");
    await card.updateComplete;
    expect(text(entry(card, "setpoint").querySelector(".name"))).toBe("zadana");
    expect(text(entry(card, "tank-setpoint").querySelector(".name"))).toBe("zadana ciepłej wody");
  });

  it("show the values at the window's end while no moment is picked; now has no time above the chart", async () => {
    const card = await shown();
    expect(valueOf(card, "flow")).toBe("50.0 °C");
    expect(valueOf(card, "setpoint")).toBe("48.0 °C");
    expect(text(root(card).querySelector(".time"))).toBe("");
    for (const line of all(card, "[data-moment]")) expect(parseFloat(line.style.left)).toBeCloseTo(100, 3);
  });

  it('show "—" for a reading unknown, unavailable, missing, unreadable or in a unit no temperature has', async () => {
    // Flow unavailable at 15:30, and no line drawn across it: its mean breaks there.
    let card = await shown({ at: FROM + 5.5 * HOUR_MS });
    expect(valueOf(card, "flow")).toBe("—");
    const mean = root(card).querySelector('[data-line="flow"]')?.getAttribute("d") ?? "";
    expect(mean.match(/M/g)).toHaveLength(2);
    expect(valueOf(card, "return")).toBe("35.0 °C");

    const history: History = {
      ...HISTORY,
      "sensor.return": [s(FROM, "abc")], // unreadable
      "sensor.tank": [s(FROM + 2 * HOUR_MS, "48")], // nothing recorded before 12:00
      "sensor.tank_setpoint": [s(FROM - HOUR_MS, "50", { unit_of_measurement: "%" })], // no temperature's unit
      "sensor.flow": [s(FROM - HOUR_MS, "unknown")],
    };
    card = await shown({ history, at: FROM + HOUR_MS });
    expect(["flow", "return", "tank", "tank-setpoint"].map((key) => valueOf(card, key))).toEqual(["—", "—", "—", "—"]);
    // A line with nothing known draws nothing; its entry stays, so the reader sees it is missing.
    expect(root(card).querySelector('[data-line="flow"]')?.getAttribute("d")).toBe("");
    expect(root(card).querySelector('[data-line="return"]')?.getAttribute("d")).toBe("");
    expect(series(card, "water")).toEqual(["flow", "return", "setpoint"]);
    // An entity the recorder has nothing of: its entry is there, "—".
    card = await shown({ history: { ...HISTORY, "sensor.tank": [] } });
    expect(valueOf(card, "tank")).toBe("—");
  });

  it("hide a line at a tap on its entry and show it again; the axis fits the lines shown", async () => {
    const card = await shown();
    const flow = entry(card, "flow");
    expect(flow.tagName).toBe("BUTTON");
    expect(flow.getAttribute("aria-pressed")).toBe("true");
    expect(Math.max(...yLabels(card, "water"))).toBeGreaterThanOrEqual(60);
    flow.click();
    await card.updateComplete;
    expect(entry(card, "flow").getAttribute("aria-pressed")).toBe("false");
    expect(root(card).querySelector('[data-line="flow"]')).toBeNull();
    expect(root(card).querySelector('[data-line="flow-band"]')).toBeNull();
    expect(root(card).querySelector('[data-line="return"]')).not.toBeNull();
    // Its value still shows; the axis fits return and the setpoint alone.
    expect(valueOf(card, "flow")).toBe("50.0 °C");
    expect(Math.max(...yLabels(card, "water"))).toBeLessThan(60);
    entry(card, "flow").click();
    await card.updateComplete;
    expect(entry(card, "flow").getAttribute("aria-pressed")).toBe("true");
    expect(root(card).querySelector('[data-line="flow"]')).not.toBeNull();
    // Every line hidden: the axis falls back, nothing breaks.
    for (const key of ["flow", "return", "setpoint"]) entry(card, key).click();
    await card.updateComplete;
    expect(yLabels(card, "water")).toEqual(fittedAxis([], axisOptions("water", "°C")).ticks);
    // A toggle is the open card's own: a new card shows every line.
    expect((await shown()).hiddenLines.size).toBe(0);
  });

  it("are real buttons at least 44 px to touch, with aria-pressed", () => {
    const css = String(SmartBoilerTimeline.styles);
    expect(css).toMatch(/\.entry \{[^}]*min-height: 44px;[^}]*min-width: 44px/);
    // Nothing later in the sheet makes an entry smaller.
    const after = css.slice(css.search(/\.entry \{[^}]*min-height: 44px/));
    expect(after).not.toMatch(/\.entry[^{,]*\{[^}]*min-(height|width): (?!44px)/);
  });
});

describe("Home Assistant's unit (I27.2)", () => {
  it("draws in °F where Home Assistant does: the legends' values and the axes", async () => {
    followUnit({ config: { unit_system: { temperature: "°F" } } });
    const card = await shown({ at: FROM + 65 * MIN });
    expect(valueOf(card, "flow")).toBe("140.0 °F");
    expect(valueOf(card, "tank")).toBe("116.6 °F");
    for (const v of yLabels(card, "water")) expect(v % 20).toBe(0);
    for (const v of yLabels(card, "hot-water")) expect(v % 10).toBe(0);
    expect(Math.max(...yLabels(card, "water"))).toBeGreaterThanOrEqual(140);
  });

  it("fits its axes by the plan's steps, scaled by 9/5 and rounded in °F", () => {
    expect(axisOptions("water", "°C")).toEqual({ round: 5, minSpan: 20, tickStep: 10, fallback: [20, 60] });
    expect(axisOptions("hot-water", "°C")).toEqual({ round: 5, minSpan: 10, tickStep: 5, fallback: [30, 60] });
    expect(axisOptions("water", "°F")).toEqual({ round: 10, minSpan: 40, tickStep: 20, fallback: [60, 140] });
    expect(axisOptions("hot-water", "°F")).toEqual({ round: 10, minSpan: 20, tickStep: 10, fallback: [80, 140] });
  });
});

describe("the hour marks and now (I27.6)", () => {
  it("are the whole hours the math picks for the plot's width, labelled by the clock, at 390 and 1280 px", async () => {
    for (const width of [PHONE, DESKTOP]) {
      const card = await shown({ plotWidth: width });
      const marks = hourMarks(FROM, TO, width, MARK_GAP_PX, "UTC");
      expect(marks.length).toBeGreaterThan(0);
      expect(all(card, "[data-hour-mark]").map((e) => text(e))).toEqual(marks.map((t) => clock(t, "en-u-hc-h23", "UTC")));
      card.remove();
    }
  });

  it("name a midnight by its day over several days", async () => {
    const from = Date.UTC(2026, 11, 5, 0, 0);
    const to = from + 3 * 24 * HOUR_MS;
    const card = await shown({ from, to, live: false, plotWidth: DESKTOP });
    const marks = hourMarks(from, to, DESKTOP, MARK_GAP_PX, "UTC");
    const midnight = marks.find((t) => new Date(t).getUTCHours() === 0);
    expect(midnight).toBeDefined();
    const labels = all(card, "[data-hour-mark]").map((e) => text(e));
    expect(labels[marks.indexOf(midnight as number)]).toBe(dayLabel(midnight as number, "en-u-hc-h23", "UTC"));
  });

  it('mark "now" at the end only where the range ends now; a past one has no moment until one is picked', async () => {
    let card = await shown();
    expect(all(card, "[data-now]").map((e) => text(e))).toEqual(["now"]);
    card = await shown({ live: false });
    expect(all(card, "[data-now]")).toHaveLength(0);
    expect(all(card, "[data-moment]")).toHaveLength(0);
    card = await shown({ live: false, at: FROM + HOUR_MS });
    expect(all(card, "[data-moment]")).toHaveLength(3);
    expect(all(card, "[data-now]")).toHaveLength(0);
    card = await shown({ hass: hass("pl") });
    expect(all(card, "[data-now]").map((e) => text(e))).toEqual(["teraz"]);
  });
});

describe("the scrubber", () => {
  it("still picks the moment for the whole overview", async () => {
    const card = await shown();
    const told: (number | null)[] = [];
    card.addEventListener("at-change", (e) => told.push((e as CustomEvent<number | null>).detail));
    const scrub = root(card).querySelector("input.scrub") as HTMLInputElement;
    scrub.value = "360";
    scrub.dispatchEvent(new Event("input"));
    scrub.value = "720";
    scrub.dispatchEvent(new Event("input"));
    expect(told).toEqual([FROM + 12 * HOUR_MS, null]);
  });
});

describe("hour mark labels (I27.6)", () => {
  it("name the hour alone on a 12-hour clock, so a phone's axis fits a mark every 3 hours", () => {
    const t = Date.UTC(2026, 11, 9, 15, 0);
    expect(hourMarkLabel(t, "en-US", "UTC")).toMatch(/^3\sPM$/u);
    expect(hourMarkLabel(t, "pl", "UTC")).toBe("15:00");
  });
});
