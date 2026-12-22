// @vitest-environment happy-dom
// A lane's bar is never drawn past either end of its lane, whatever the lane's width, the window
// and the time — also where its caller's CSS gives the bar a least width in px (the day chart's
// and the Burner tab's `.burn`). Found by CI (2026-12-22, PR #583's full run): at 390 px a burn
// begun a minute before the end of the day chart stayed anchored at the left, its 0.25 % less
// than the CSS's 2 px, and its `min-width` put it 1 px past the card. happy-dom lays nothing out,
// so the geometry is worked out here from the style, as a browser would, on a lane of a given
// width: `left`, `right`, `width` and `min-width` in %, px, `calc()`, `min()` and `max()`.
import { afterEach, describe, expect, it } from "vitest";
import burner from "./burner-view.ts?raw";
import { SmartBoilerBurner } from "./burner-view";
import journal from "./journal-view.ts?raw";
import { HOUR_MS, MIN_BAR_PERCENT, BAR_MIN_PX, barStyle, type History, type Sample } from "./timeline";
import timeline from "./timeline-card.ts?raw";
import { SmartBoilerTimeline } from "./timeline-card";
import type { HomeAssistant, Installation } from "./types";

const EPS = 1e-6;

/** `barStyle` writes each share in % with 3 decimals: up to 0.0005 % of the lane in the start and
 * as much in the width, so 0.001 % of the lane in the end, and a little for the float error. */
function near(actual: number, expected: number, lane: number, what = ""): void {
  expect(Math.abs(actual - expected), `${what}: ${actual} against ${expected} on ${lane} px`).toBeLessThanOrEqual(lane * 1e-5 + 1e-6);
}

// --- a small layout: a bar's style on a lane of a given width ---------------------------------

/** The px a CSS length gives on a lane `lane` px wide: `12.5%`, `2px`, `calc(100% - 2px)`,
 * `min(a, b)`, `max(a, b)`, bare numbers. Throws on what it cannot read (so a style the helper
 * does not know fails loudly, never passes). */
function length(expression: string, lane: number): number {
  let at = 0;
  const text = expression.trim();
  const skip = () => {
    while (text[at] === " ") at++;
  };
  function sum(): number {
    let value = product();
    for (skip(); text[at] === "+" || text[at] === "-"; skip()) {
      const sign = text[at++];
      const next = product();
      value = sign === "+" ? value + next : value - next;
    }
    return value;
  }
  function product(): number {
    let value = atom();
    for (skip(); text[at] === "*" || text[at] === "/"; skip()) {
      const sign = text[at++];
      const next = atom();
      value = sign === "*" ? value * next : value / next;
    }
    return value;
  }
  function atom(): number {
    skip();
    if (text[at] === "(") {
      at++;
      const value = sum();
      skip();
      if (text[at++] !== ")") throw new Error(`unclosed bracket in "${text}"`);
      return value;
    }
    const name = /^[a-z]+/.exec(text.slice(at));
    if (name) {
      at += name[0].length;
      skip();
      if (text[at++] !== "(") throw new Error(`"${name[0]}" without brackets in "${text}"`);
      const args = [sum()];
      for (skip(); text[at] === ","; skip()) {
        at++;
        args.push(sum());
      }
      if (text[at++] !== ")") throw new Error(`unclosed function in "${text}"`);
      if (name[0] === "min") return Math.min(...args);
      if (name[0] === "max") return Math.max(...args);
      if (name[0] === "calc") return args[0];
      if (name[0] === "clamp") return Math.min(Math.max(args[0], args[1]), args[2]);
      throw new Error(`unknown function "${name[0]}" in "${text}"`);
    }
    const number = /^-?(\d+\.?\d*|\.\d+)(e-?\d+)?(%|px)?/i.exec(text.slice(at));
    if (!number) throw new Error(`cannot read "${text.slice(at)}" in "${text}"`);
    at += number[0].length;
    const value = Number.parseFloat(number[0]);
    return number[3] === "%" ? (value / 100) * lane : value;
  }
  const value = sum();
  skip();
  if (at !== text.length) throw new Error(`cannot read "${text.slice(at)}" in "${text}"`);
  return value;
}

/** A style's declarations by name. */
function declarations(style: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const part of style.split(";")) {
    const [name, ...value] = part.split(":");
    if (name.trim()) out[name.trim()] = value.join(":").trim();
  }
  return out;
}

/** The bar's start and end in px on a lane `lane` px wide, as an absolutely placed box: its
 * width is the style's own, at least `cssMin` (the CSS rule's `min-width`) and the style's own
 * `min-width`; placed by `left` where it has one, else by `right`. */
function geometry(style: string, lane: number, cssMin = 0): [number, number] {
  const d = declarations(style);
  const width = Math.max(d.width ? length(d.width, lane) : 0, cssMin, d["min-width"] ? length(d["min-width"], lane) : 0);
  const start = d.left !== undefined ? length(d.left, lane) : d.right !== undefined ? lane - length(d.right, lane) - width : 0;
  return [start, start + width];
}

/** What the style was before the fix, for a bar away from the ends: its place and width. */
function today(a: number, b: number, from: number, to: number, lane: number, cssMin: number): [number, number] {
  const share = (t: number) => Math.min(100, Math.max(0, ((t - from) / (to - from)) * 100));
  const start = share(a);
  const width = Math.min(100, Math.max(MIN_BAR_PERCENT, share(b) - start));
  const wide = Math.max((width / 100) * lane, cssMin);
  return start + width >= 100 ? [lane - wide, lane] : [(start / 100) * lane, (start / 100) * lane + wide];
}

const LANES = [100, 300, 390, 1200];
const DAY: [number, number] = [0, 86400];

/** The bar must be inside the lane, whatever the lane. */
function expectInside(style: string, what: string, cssMin: number): void {
  expect(style, what).not.toMatch(/NaN|Infinity/);
  for (const lane of LANES) {
    const [start, end] = geometry(style, lane, cssMin);
    expect(start, `${what} on ${lane} px: ${style}`).toBeGreaterThanOrEqual(-EPS);
    expect(end, `${what} on ${lane} px: ${style}`).toBeLessThanOrEqual(lane + EPS);
  }
}

// --- the bar's placement -----------------------------------------------------------------------

describe("a lane's bar with a least width in px", () => {
  it("has one shared px value, 2 px, as the page's CSS has it today", () => {
    expect(BAR_MIN_PX).toBe(2);
  });

  it("ending just before the lane's end stays inside a narrow lane (CI, 2026-12-22)", () => {
    // S = 99.6 %, W = 0.25 % (S + W < 100): at 300 px the 0.25 % is 0.75 px, the CSS makes it 2 px.
    const [from, to] = DAY;
    const a = 0.996 * to;
    const style = barStyle(a, a + 0.0025 * to, from, to, BAR_MIN_PX);
    const [start, end] = geometry(style, 300, BAR_MIN_PX);
    expect(end).toBeLessThanOrEqual(300 + EPS);
    // Its least width is kept: it grows inwards, not away.
    expect(end - start).toBeGreaterThanOrEqual(BAR_MIN_PX - EPS);
    expect(start).toBeGreaterThanOrEqual(-EPS);
    // The fault of CI: a burn of 10 s begun 300 s before the end of a 24 h window (S = 99.653 %,
    // W = 0.25 %, S + W = 99.903 % < 100, so left-anchored) on a 290 px lane (the day chart at
    // 390 px): 0.25 % is 0.725 px, the CSS's 2 px put its right edge at 290.99 px before the fix.
    const short = barStyle(to - 300, to - 290, from, to, BAR_MIN_PX);
    expect(short).toMatch(/^left:/);
    const [s2, e2] = geometry(short, 290, BAR_MIN_PX);
    expect(e2).toBeLessThanOrEqual(290 + EPS);
    expect(e2 - s2).toBeGreaterThanOrEqual(BAR_MIN_PX - EPS);
  });

  it("ending just before the lane's end stays inside a wide lane, and keeps its place", () => {
    const [from, to] = DAY;
    const a = 0.996 * to;
    const style = barStyle(a, a + 0.0025 * to, from, to, BAR_MIN_PX);
    const [start, end] = geometry(style, 1200, BAR_MIN_PX);
    expect(end).toBeLessThanOrEqual(1200 + EPS);
    // 0.25 % of 1200 px is 3 px: more than the least width, nothing to move.
    const [wasStart, wasEnd] = today(a, a + 0.0025 * to, from, to, 1200, BAR_MIN_PX);
    near(start, wasStart, 1200, "start");
    near(end, wasEnd, 1200, "end");
  });

  it("stays inside every lane for a short stretch anywhere near the end", () => {
    const [from, to] = DAY;
    for (let behind = 0; behind <= 600; behind += 7) {
      for (const length of [0, 1, 60, 216, 300, 3600]) {
        const a = to - behind - length;
        expectInside(barStyle(a, a + length, from, to, BAR_MIN_PX), `${behind} s before the end, ${length} s long`, BAR_MIN_PX);
      }
    }
  });

  it("at the very end is anchored there, as it is today", () => {
    const [from, to] = DAY;
    expect(barStyle(86399, 86400, from, to, BAR_MIN_PX)).toMatch(/^right: 0%/);
    expect(barStyle(86400, 86400, from, to, BAR_MIN_PX)).toMatch(/^right: 0%/);
    expect(barStyle(86000, 86400, from, to, BAR_MIN_PX)).toMatch(/^right: 0%/);
    for (const lane of LANES) {
      const [, end] = geometry(barStyle(86399, 86400, from, to, BAR_MIN_PX), lane, BAR_MIN_PX);
      expect(end).toBeCloseTo(lane, 6);
    }
  });

  it("in the middle keeps its place and its width, on a narrow and a wide lane", () => {
    const [from, to] = DAY;
    for (const [a, b] of [
      [43200, 46800], // an hour
      [20000, 20600],
      [43200, 43201], // a second: at its least width, as the CSS makes it
      [1000, 1060],
    ]) {
      for (const lane of LANES) {
        const [start, end] = geometry(barStyle(a, b, from, to, BAR_MIN_PX), lane, BAR_MIN_PX);
        const [wasStart, wasEnd] = today(a, b, from, to, lane, BAR_MIN_PX);
        near(start, wasStart, lane, `${a}-${b} start`);
        near(end, wasEnd, lane, `${a}-${b} end`);
      }
    }
  });

  it("at the very start has its left at 0", () => {
    const [from, to] = DAY;
    for (const [a, b] of [
      [0, 60],
      [0, 0],
      [-600, 30], // running as the lane began
      [-100, 0],
    ]) {
      const style = barStyle(a, b, from, to, BAR_MIN_PX);
      expect(style).not.toMatch(/right:/);
      for (const lane of LANES) {
        const [start, end] = geometry(style, lane, BAR_MIN_PX);
        expect(start, `${a}-${b} on ${lane}`).toBeCloseTo(0, 6);
        expect(end - start).toBeGreaterThanOrEqual(BAR_MIN_PX - EPS);
        expect(end).toBeLessThanOrEqual(lane + EPS);
      }
    }
  });

  it("longer than the lane is cut to it, whichever end it runs past", () => {
    const [from, to] = DAY;
    for (const [a, b] of [
      [-100, 90000], // both ends
      [-100, 43200], // the start
      [43200, 90000], // the end
    ]) {
      for (const lane of LANES) {
        const [start, end] = geometry(barStyle(a, b, from, to, BAR_MIN_PX), lane, BAR_MIN_PX);
        const [wasStart, wasEnd] = today(a, b, from, to, lane, BAR_MIN_PX);
        expect(start).toBeGreaterThanOrEqual(-EPS);
        expect(end).toBeLessThanOrEqual(lane + EPS);
        near(start, wasStart, lane, `${a}-${b} start`);
        near(end, wasEnd, lane, `${a}-${b} end`);
      }
    }
    const [start, end] = geometry(barStyle(-100, 90000, from, to, BAR_MIN_PX), 300, BAR_MIN_PX);
    expect([start, end]).toEqual([0, 300]);
  });

  it("stays inside a window that is not a day, nor starts at 0", () => {
    // A week in epoch ms, and 15 minutes: the lane's own units do not matter.
    const week: [number, number] = [Date.UTC(2026, 11, 8), Date.UTC(2026, 11, 15)];
    const quarter: [number, number] = [Date.UTC(2026, 11, 8, 10), Date.UTC(2026, 11, 8, 10, 15)];
    for (const [from, to] of [week, quarter]) {
      for (const behind of [0, 1000, 60_000, 0.002 * (to - from), 0.0026 * (to - from), 0.01 * (to - from)]) {
        const a = to - behind - 1000;
        expectInside(barStyle(a, a + 1000, from, to, BAR_MIN_PX), `window ${to - from} ms, ${behind} before the end`, BAR_MIN_PX);
      }
    }
  });
});

describe("a lane's bar with no least width in px (the Journal's spans)", () => {
  it("is the style it was: left and width, or right and width, in %", () => {
    const [from, to] = DAY;
    expect(barStyle(43200, 43201, from, to)).toBe("left: 50.000%; width: 0.250%");
    expect(barStyle(0, 60, from, to)).toBe("left: 0.000%; width: 0.250%");
    expect(barStyle(43200, 64800, from, to)).toBe("left: 50.000%; width: 25.000%");
    expect(barStyle(86399, 86400, from, to)).toBe("right: 0%; width: 0.250%");
    expect(barStyle(-100, 90000, from, to)).toBe("right: 0%; width: 100.000%");
  });

  it("is the same for an absent, undefined or zero least width", () => {
    const [from, to] = DAY;
    for (const [a, b] of [
      [43200, 43201],
      [0, 60],
      [86399, 86400],
      [86000, 86100],
      [-5, 90000],
    ]) {
      const plain = barStyle(a, b, from, to);
      expect(barStyle(a, b, from, to, undefined)).toBe(plain);
      expect(barStyle(a, b, from, to, 0)).toBe(plain);
    }
  });

  it("stays inside its lane on any input, as before", () => {
    const [from, to] = DAY;
    for (let a = 0; a <= 86400; a += 997) expectInside(barStyle(a, a + 5, from, to), `${a}`, 0);
  });
});

describe("a bar given wrong input", () => {
  const CASES: [string, number, number, number, number][] = [
    // [name, a, b, from, to]
    ["a window of no length", 5, 10, 10, 10],
    ["a window running backwards", 5, 10, 10, 5],
    ["a window of no length, bar at it", 10, 10, 10, 10],
    ["a start that is NaN", NaN, 100, 0, 1000],
    ["an end that is NaN", 100, NaN, 0, 1000],
    ["both ends NaN", NaN, NaN, 0, 1000],
    ["a window start that is NaN", 100, 200, NaN, 1000],
    ["a window end that is NaN", 100, 200, 0, NaN],
    ["a start at -Infinity", -Infinity, 100, 0, 1000],
    ["a start at +Infinity", Infinity, Infinity, 0, 1000],
    ["an end at +Infinity", 100, Infinity, 0, 1000],
    ["an end at -Infinity", 100, -Infinity, 0, 1000],
    ["a window start at -Infinity", 100, 200, -Infinity, 1000],
    ["a window start at +Infinity", 100, 200, Infinity, 1000],
    ["a window end at +Infinity", 100, 200, 0, Infinity],
    ["a window end at -Infinity", 100, 200, 0, -Infinity],
    ["a finite window end with an infinite start", -Infinity, 200, Infinity, 1000],
    ["all infinite", Infinity, -Infinity, -Infinity, Infinity],
    ["its end before its start", 600, 100, 0, 1000],
    ["its end at its start", 600, 600, 0, 1000],
    ["its end before its start, at the lane's end", 1000, 999, 0, 1000],
    ["both before the window", -500, -400, 0, 1000],
    ["both after the window", 1500, 1600, 0, 1000],
    ["its start before and its end after", -500, 1600, 0, 1000],
    ["its start before the window, backwards", 500, -500, 0, 1000],
    ["its start after the window, backwards", 1600, 500, 0, 1000],
  ];

  for (const [name, a, b, from, to] of CASES) {
    it(`stays inside the lane and holds no NaN or Infinity: ${name}`, () => {
      expectInside(barStyle(a, b, from, to, BAR_MIN_PX), name, BAR_MIN_PX);
      expectInside(barStyle(a, b, from, to), name, 0);
    });
  }

  it("draws a share that cannot be worked out at the lane's start, as a window of no length", () => {
    // `to <= from` is drawn at the start; so is a NaN time (never `left: NaN%`).
    for (const style of [barStyle(5, 10, 10, 10), barStyle(NaN, 100, 0, 1000), barStyle(100, 200, NaN, 1000)]) {
      expect(style).not.toMatch(/NaN|Infinity/);
      expect(geometry(style, 300, 0)[0]).toBeGreaterThanOrEqual(0);
    }
    expect(geometry(barStyle(NaN, NaN, 0, 1000), 300, 0)[0]).toBeCloseTo(0, 6);
    expect(geometry(barStyle(5, 10, 10, 10, BAR_MIN_PX), 300, BAR_MIN_PX)[0]).toBeCloseTo(0, 6);
  });

  it("ignores a least width in px that is not a usable number, with no NaN or Infinity in its style", () => {
    const [from, to] = DAY;
    for (const bad of [NaN, -3, -Infinity, Infinity]) {
      for (const [a, b] of [
        [43200, 43201],
        [86399, 86400],
        [86000, 86100],
        [0, 1],
      ]) {
        const style = barStyle(a, b, from, to, bad);
        expect(style, `${bad}: ${a}-${b}`).not.toMatch(/NaN|Infinity/);
        // No least width asked for in the style: the bar is as the plain one's.
        if (Number.isNaN(bad) || bad < 0) expect(style).toBe(barStyle(a, b, from, to));
      }
    }
  });
});

// --- the callers: their CSS and the least width they pass ---------------------------------------

/** The px the `.burn` rule of a view's styles gives as its least width. */
function burnMinWidth(styles: unknown): number {
  const css = String(styles).replace(/\/\*[\s\S]*?\*\//g, "");
  const rule = /(^|[\s}])\.burn\s*\{([^}]*)\}/.exec(css);
  expect(rule, "a .burn rule").not.toBeNull();
  const min = /min-width:\s*([\d.]+)px/.exec((rule as RegExpExecArray)[2]);
  expect(min, ".burn's min-width in px").not.toBeNull();
  return Number((min as RegExpExecArray)[1]);
}

/** The arguments of every `barStyle(…)` call in a source. */
function barCalls(source: string): string[][] {
  return [...source.matchAll(/barStyle\(([^)]*)\)/g)].map((m) => m[1].split(",").map((arg) => arg.trim()));
}

describe("the callers with a px least width", () => {
  it("have the CSS's least width the shared px value, the day chart's and the Burner tab's", () => {
    expect(burnMinWidth(SmartBoilerTimeline.styles)).toBe(BAR_MIN_PX);
    expect(burnMinWidth(SmartBoilerBurner.styles)).toBe(BAR_MIN_PX);
  });

  it("pass it to barStyle: the day chart's two lanes, the Burner tab's", () => {
    const cards = barCalls(timeline);
    expect(cards, "the day chart's lanes").toHaveLength(2);
    const tab = barCalls(burner);
    expect(tab, "the Burner tab's lane").toHaveLength(1);
    for (const args of [...cards, ...tab]) {
      expect(args, args.join(", ")).toHaveLength(5);
      expect(args[4]).toBe("BAR_MIN_PX");
    }
  });

  it("leave the Journal's spans as they were, with no px least width", () => {
    const spans = barCalls(journal);
    expect(spans).toHaveLength(1);
    expect(spans[0]).toHaveLength(4);
  });
});

// --- the day chart, drawn --------------------------------------------------------------------------

describe("the day chart's burn lane, drawn", () => {
  const FROM = Date.UTC(2026, 11, 22, 7, 0);
  const TO = FROM + 24 * HOUR_MS;
  const s = (t: number, state: string): Sample => ({ t, state, attributes: {} });
  const INSTALLATION = {
    entry_id: "e",
    title: "Boiler",
    boiler: { type: "single_tank", dhw: "storage", condensing: true },
    circuits: [],
    signals: { flow: "sensor.flow", return: "sensor.return", flame: "binary_sensor.flame" },
    heat_demand: null,
    weather: null,
    entities: {},
    curve: null,
    short_burn_min: 10,
  } as unknown as Installation;
  const hass = {
    language: "en",
    locale: { language: "en", time_zone: "server", time_format: "24" },
    config: { time_zone: "UTC" },
    states: {},
  } as unknown as HomeAssistant;

  afterEach(() => {
    document.body.innerHTML = "";
  });

  async function drawn(flame: Sample[]): Promise<HTMLElement[]> {
    const card = new SmartBoilerTimeline();
    const history: History = { "sensor.flow": [{ t: FROM, state: "40", attributes: { unit_of_measurement: "°C" } }], "binary_sensor.flame": flame };
    Object.assign(card, { hass, installation: INSTALLATION, history, from: FROM, to: TO, at: null, status: "ready", live: true, plotWidth: 290 });
    document.body.append(card);
    await card.updateComplete;
    return [...(card.shadowRoot as ShadowRoot).querySelectorAll<HTMLElement>('[data-lane="flame"] .burn')];
  }

  it("keeps a burn begun a few minutes before its end inside a narrow lane, at any of its widths", async () => {
    // Each begins within the last 0.4 % of the window (345 s) and ends before the end.
    for (const [begin, end] of [
      [-300, -240],
      [-250, -100],
      [-220, -215],
      [-200, -199],
      [-120, -60],
      [-60, -59],
    ]) {
      const bars = await drawn([s(FROM - HOUR_MS, "off"), s(TO + begin * 1000, "on"), s(TO + end * 1000, "off")]);
      expect(bars, `${begin}..${end}`).toHaveLength(1);
      expectInside(bars[0].getAttribute("style") as string, `${begin}..${end}`, BAR_MIN_PX);
      document.body.innerHTML = "";
    }
  });

  it("keeps a burn in the middle where it was", async () => {
    const bars = await drawn([s(FROM - HOUR_MS, "off"), s(FROM + 12 * HOUR_MS, "on"), s(FROM + 13 * HOUR_MS, "off")]);
    expect(bars).toHaveLength(1);
    for (const lane of [290, 1180]) {
      const [start, end] = geometry(bars[0].getAttribute("style") as string, lane, BAR_MIN_PX);
      near(start, (12 / 24) * lane, lane, "start");
      near(end - start, lane / 24, lane, "width");
    }
  });
});
