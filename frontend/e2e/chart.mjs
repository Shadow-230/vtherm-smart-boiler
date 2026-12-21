// I27 — the Overview's chart readable on a phone (docs/en/development/plans/plan-i27-overview-chart.md,
// I27.8): its three charts on one time axis — the boiler's water, hot water, the boiler's work —
// drawn on a dense day (fixtures/chart-day.js) and checked in the browser, on the Boiler page, on
// the card of a dashboard of one's own and in the VTherm Dashboard (page.mjs, dashboard.mjs).
//
// The day is put into the page before its scripts run (`installChartDay`): the sample's own
// answers pass through, but for the overview's history read — answered from the dense day — and,
// without hot water, the installation, from which the tank's two entities are taken out. On the
// Boiler page the plugin's elements get it with their `hass`; in the VTherm Dashboard the harness
// hands it the sample (harness/dashboard-host.js), so the commands it counts stay counted.
//
// What is checked, by the hooks the chart's elements carry: `data-chart` ("water", "hot-water",
// "work") on each chart; `data-series` on each legend button ("flow", "return", "setpoint",
// "tank", "tank-setpoint"); `data-line` on each line drawn ("flow", "flow-band", "return",
// "setpoint", "tank", "tank-setpoint"), absent or empty once hidden; `rect.charge` for each
// hot-water charge shaded on the boiler's water; `data-lane` on each lane ("demand", "flame",
// "ch", "dhw"); `data-moment` on each chart's moment line and `data-moment-label` on the moment's
// time; `data-hour-mark` on each hour label, `data-now` on the "now" at the end:
// - the three charts, one under the other — hot water only where its entities are picked —, the
//   charges shaded on the boiler's water;
// - the hour marks: at least HOUR_MARKS_MIN for a day; none of them, nor "now", touching another
//   or past the card;
// - one moment line in each chart, all at one x, and one moment's time, above the first chart and
//   inside the card — at the moment picked on the scrubber too;
// - the legend: a button for each line shown, at least LEGEND_MIN_PX tall and wide, `aria-pressed`
//   "true" or "false"; a click flips it and hides its line, a second click brings both back;
// - the lanes, each once, in the boiler's work;
// - nothing in the chart, or around it, scrolls sideways;
// - and, where the dense day was put in, that the chart was drawn from it.
// The checks are tested on purpose-made defects (harness/chart-selftest.html, selftest.mjs), and
// the day itself on its shape (`dayProblems`), which needs no browser.
import { checkLayout, fit, open, report, screenshot } from "./browser.mjs";
import { chartDay } from "./fixtures/chart-day.js";

/** Where the browser imports the dense day from (server.mjs serves e2e/fixtures/ there). */
export const CHART_DAY_MODULE = "/e2e/fixtures/chart-day.js";
/** I27.5: each legend entry a real button with a touch area of at least 44 × 44 px. */
export const LEGEND_MIN_PX = 44;
/** I27.6: an hour mark every 3 h for a day — at least 6 on the last 24 h, whatever the hour. */
export const HOUR_MARKS_MIN = 6;
// On a phone (a view under 600 px) a mark every 4 hours is enough, "now" taking the last place.
export const HOUR_MARKS_MIN_PHONE = 4;

/**
 * Run in the page before its scripts (Playwright's `addInitScript`): the dense day in place of the
 * sample's history, `window.e2eChartDay` for the tests and the harness. Self-contained: handed to
 * the browser whole. `hotWater: false` takes the tank's temperature and setpoint out of the
 * installation the page reads; `module` is where the day is imported from.
 */
export function chartDayHook({ hotWater, module }) {
  const ours = new WeakSet(); // the `callWS` this puts in
  const kept = new WeakMap(); // each `hass` given, and its copy with the day in it
  let installation = null;
  let day = null;
  const state = { hotWater, served: 0, wrap: (hass) => wrap(hass) };
  window.e2eChartDay = state;
  // The installation's entities by the day's roles (fixtures/chart-day.js, ROLES).
  const roles = (found) => ({
    flow: found.signals?.flow,
    return: found.signals?.return,
    tank: found.signals?.dhw_temperature,
    tank_setpoint: found.signals?.dhw_setpoint,
    flame: found.signals?.flame,
    ch: found.signals?.ch_active,
    dhw: found.signals?.dhw_active,
    modulation: found.signals?.modulation,
    demand: found.heat_demand,
    called: found.entities?.boiler_called,
    setpoint: found.entities?.control_setpoint,
  });
  const strip = (found) => {
    const out = structuredClone(found);
    if (!hotWater && out?.signals) {
      delete out.signals.dhw_temperature;
      delete out.signals.dhw_setpoint;
    }
    return out;
  };
  function wrap(hass) {
    if (!hass || typeof hass !== "object" || typeof hass.callWS !== "function" || ours.has(hass.callWS)) return hass;
    if (kept.has(hass)) return kept.get(hass);
    const callWS = async (message) => {
      const type = String(message?.type ?? "");
      if (type === "vtherm_smart_boiler/installation") {
        installation = strip(await hass.callWS(message));
        return structuredClone(installation);
      }
      const flow = installation?.signals?.flow;
      // The overview's read — it asks the flow —, not the curve's week.
      if (type === "history/history_during_period" && flow && message.entity_ids?.includes(flow)) {
        day ??= import(module);
        const [answer, { chartDay: dayOf }] = await Promise.all([hass.callWS(message), day]);
        const found = dayOf({
          start: Date.parse(message.start_time) / 1000,
          end: Date.parse(message.end_time) / 1000,
          hotWater,
        });
        for (const [role, entityId] of Object.entries(roles(installation))) {
          if (entityId && found[role] && message.entity_ids.includes(entityId)) answer[entityId] = found[role];
        }
        state.served += 1;
        return answer;
      }
      return hass.callWS(message);
    };
    ours.add(callWS);
    const out = { ...hass, callWS };
    kept.set(hass, out);
    return out;
  }
  // The VTherm Dashboard: the harness hands it the sample (dashboard-host.js, `mount`).
  if (new URLSearchParams(location.search).has("dashboard")) return;
  // The Boiler page and the cards: each of the plugin's elements given `hass` gets the copy.
  const define = CustomElementRegistry.prototype.define;
  CustomElementRegistry.prototype.define = function (name, constructor, options) {
    define.call(this, name, constructor, options);
    if (!String(name).startsWith("vtherm-smart-boiler-")) return;
    let found;
    for (let proto = constructor.prototype; proto && !found; proto = Object.getPrototypeOf(proto)) {
      found = Object.getOwnPropertyDescriptor(proto, "hass");
    }
    if (!found?.set) return;
    Object.defineProperty(constructor.prototype, "hass", {
      configurable: true,
      enumerable: found.enumerable,
      get: found.get,
      set(value) {
        found.set.call(this, wrap(value));
      },
    });
  };
}

/** Puts the dense day into the page before it loads. */
export function installChartDay(page, { hotWater }) {
  return page.addInitScript(chartDayHook, { hotWater, module: CHART_DAY_MODULE });
}

/**
 * The checks, run in the page; self-contained, handed to the browser whole. `what`:
 * - "layout": the charts, the charges shaded (`charges`), the hour marks (`hourMarksMin`), the
 *   moment lines and time, the legends (`legendMinPx`), the lanes, sideways scrolling — hot water
 *   wanted or not by `hotWater`; each group of charts (the element that holds them) marked
 *   `data-e2e-group` with its number, for the clicks; resolves to `{ problems, groups: [{ index,
 *   label, legend, scrubber }] }`;
 * - "moment": the moment lines and time only, one in each chart and one time where
 *   `requireMoment`, at one x;
 * - "legend": the state of one legend button of a group (`group`, `series`): its `aria-pressed`,
 *   what its chart draws, and how many lines it governs there are, by their `data-line`, and drawn.
 */
export function inspectCharts(options) {
  const OURS = "vtherm-smart-boiler-";
  const TOLERANCE = 1;
  const MIN_GAP = 2;
  const NAMES = ["water", "hot-water", "work"];
  const SERIES = { flow: "water", return: "water", setpoint: "water", tank: "hot-water", "tank-setpoint": "hot-water" };
  // I29.3, I30: a circuit's own chart, as many as the installation has: its supply (a mixing
  // valve the plugin runs: its mixed water), its return and that valve's setpoint, by circuit.
  const CIRCUIT_SERIES = /^(mixed|supply|circuit-return|mixed-setpoint):.+$/;
  /** The lines each legend button shows and hides, by their `data-line`. */
  const LINES = { flow: ["flow", "flow-band"], return: ["return"], setpoint: ["setpoint"], tank: ["tank"], "tank-setpoint": ["tank-setpoint"] };
  const LANES = ["demand", "flame", "ch", "dhw"];
  const SHAPES = ["path", "line", "polyline", "polygon", "rect", "circle", "ellipse"];
  const problems = [];

  const parentOf = (el) => el.assignedSlot ?? el.parentElement ?? el.getRootNode().host ?? null;
  const collect = (root, found = []) => {
    for (const el of root.querySelectorAll("*")) {
      found.push(el);
      if (el.shadowRoot) collect(el.shadowRoot, found);
    }
    return found;
  };
  const all = collect(document);
  const inside = (outer, el) => {
    for (let e = el; e; e = parentOf(e)) if (e === outer) return true;
    return false;
  };
  // Drawn: no box around it hidden or see-through, and a box of its own.
  const visible = (el) => {
    if (getComputedStyle(el).visibility === "hidden") return false;
    for (let e = el; e instanceof Element; e = parentOf(e)) {
      const s = getComputedStyle(e);
      if (s.display === "none" || parseFloat(s.opacity) === 0) return false;
    }
    const r = el.getBoundingClientRect();
    return r.width > 0 || r.height > 0;
  };
  // Of elements marked alike, those not inside another one of them.
  const outermost = (list) => list.filter((el) => !list.some((other) => other !== el && inside(other, el)));
  const named = (el) => `${el.localName}${el.classList?.length ? `.${el.classList[0]}` : ""}`;
  const charts = all.filter((el) => el.hasAttribute("data-chart"));

  // A group: the nearest of the plugin's elements around a chart that holds another chart too.
  const groupOf = (chart) => {
    const ancestors = [];
    for (let e = parentOf(chart); e; e = parentOf(e)) if (e.localName?.startsWith(OURS)) ancestors.push(e);
    return ancestors.find((a) => charts.some((c) => c !== chart && inside(a, c))) ?? ancestors[0] ?? document.body;
  };
  const groups = new Map();
  for (const chart of charts) groups.set(groupOf(chart), [...(groups.get(groupOf(chart)) ?? []), chart]);

  // The card a group of charts stands in: the nearest card around its first chart, else its host.
  const cardBox = (host, own) => {
    for (let e = parentOf(own[0]); e; e = parentOf(e)) {
      if (e instanceof Element && (e.localName === "ha-card" || e.classList.contains("card")) && visible(e)) return e.getBoundingClientRect();
    }
    return host.getBoundingClientRect();
  };
  // A text's own box: its words where it holds no element, else its box.
  const extent = (el) => {
    if (el instanceof SVGElement || el.children.length) return el.getBoundingClientRect();
    const range = document.createRange();
    range.selectNodeContents(el);
    const r = range.getBoundingClientRect();
    return r.width > 0 ? r : el.getBoundingClientRect();
  };
  const words = (el) => (el.textContent ?? "").replace(/\s+/g, " ").trim();
  const pastSides = (label, what, r, box) => {
    const left = box.left - r.left;
    const right = r.right - box.right;
    if (left > TOLERANCE) problems.push(`${label}: ${what} reaches ${Math.round(left)} px past the left side of its card`);
    if (right > TOLERANCE) problems.push(`${label}: ${what} reaches ${Math.round(right)} px past the right side of its card`);
  };

  const momentLines = (label, own, members, host) => {
    const found = [];
    let first = null;
    for (const name of NAMES) {
      const chart = outermost(own.filter((c) => c.getAttribute("data-chart") === name && visible(c)))[0];
      if (!chart) continue;
      first ??= { name, top: chart.getBoundingClientRect().top };
      const lines = outermost(members.filter((el) => el.hasAttribute("data-moment") && inside(chart, el) && visible(el)));
      if (lines.length > 1 || (options.requireMoment && lines.length === 0)) {
        problems.push(`${label}: ${lines.length} moment lines in the ${name} chart, not one`);
      }
      if (lines.length) {
        const r = lines[0].getBoundingClientRect();
        found.push({ name, x: r.left + r.width / 2 });
      }
    }
    const xs = found.map((line) => line.x);
    if (xs.length > 1 && Math.max(...xs) - Math.min(...xs) > 1.5) {
      problems.push(`${label}: the moment lines not at one x (${found.map((line) => `${line.name} ${line.x.toFixed(1)}`).join(", ")})`);
    }
    // The moment's time: one, above the first chart drawn, inside the card.
    const times = outermost(members.filter((el) => el.hasAttribute("data-moment-label") && visible(el) && words(el)));
    if (times.length > 1) problems.push(`${label}: ${times.length} moment's times, not one`);
    if (options.requireMoment && !times.length) problems.push(`${label}: no moment's time (data-moment-label)`);
    if (times.length) {
      const r = extent(times[0]);
      if (first && r.top > first.top + TOLERANCE) problems.push(`${label}: the moment's time "${words(times[0])}" not above the ${first.name} chart`);
      pastSides(label, `the moment's time "${words(times[0])}"`, r, cardBox(host, own));
    }
  };

  if (options.what === "legend") {
    const host = all.find((el) => el.getAttribute("data-e2e-group") === String(options.group));
    const members = host ? all.filter((el) => inside(host, el)) : [];
    const button = members.find((el) => el.localName === "button" && el.getAttribute("data-series") === options.series);
    const home = charts.find((c) => button && inside(c, button));
    const chartName = home?.getAttribute("data-chart") ?? SERIES[options.series];
    const chart = outermost(members.filter((el) => el.getAttribute("data-chart") === chartName))[0];
    const shows = (el) => {
      if (!visible(el)) return false;
      if (el.localName === "path") return Boolean(el.getAttribute("d")?.trim());
      if (el.localName === "polyline" || el.localName === "polygon") return Boolean(el.getAttribute("points")?.trim());
      return true;
    };
    const drawn = chart
      ? members
          .filter((el) => inside(chart, el) && SHAPES.includes(el.localName) && shows(el))
          .map((el) => {
            const s = getComputedStyle(el);
            return `${el.localName}.${[...el.classList].sort().join(".")}|${s.stroke}|${s.fill}|${s.strokeDasharray}`;
          })
          .sort()
      : [];
    const marked = members.filter((el) => LINES[options.series]?.includes(el.getAttribute("data-line")));
    return {
      pressed: button?.getAttribute("aria-pressed") ?? null,
      drawn,
      marked: marked.length,
      markedShown: marked.filter(shows).length,
    };
  }

  if (!charts.length) {
    problems.push("no chart marked data-chart: the Overview's three charts (I27) are not drawn");
    return { problems, groups: [] };
  }
  const pageScrolls = () => {
    if (document.documentElement.scrollWidth > window.innerWidth + TOLERANCE) {
      problems.push(`the page scrolls sideways: ${document.documentElement.scrollWidth} px wide on a ${window.innerWidth} px screen`);
    }
  };
  if (options.what === "moment") {
    for (const [host, own] of groups) momentLines(host.localName, own, all.filter((el) => el !== host && inside(host, el)), host);
    pageScrolls();
    return { problems, groups: [] };
  }

  const out = [];
  let index = 0;
  for (const [host, own] of groups) {
    const label = host.localName;
    host.setAttribute("data-e2e-group", String(index));
    const members = all.filter((el) => el !== host && inside(host, el));

    // The three charts, one under the other; hot water only with its entities.
    const shown = {};
    for (const name of NAMES) {
      const found = outermost(own.filter((c) => c.getAttribute("data-chart") === name && visible(c)));
      const wanted = name !== "hot-water" || options.hotWater;
      if (wanted && !found.length) problems.push(`${label}: no ${name} chart (data-chart="${name}")`);
      if (!wanted && found.length) problems.push(`${label}: a hot-water chart without the tank's entities`);
      if (found.length > 1) problems.push(`${label}: ${found.length} ${name} charts, not one`);
      if (found.length) shown[name] = found[0];
    }
    for (const chart of own) {
      if (!NAMES.includes(chart.getAttribute("data-chart")) && chart.getAttribute("data-chart") !== "circuit") problems.push(`${label}: an unknown chart data-chart="${chart.getAttribute("data-chart")}"`);
    }
    const order = NAMES.filter((name) => shown[name]);
    for (let i = 1; i < order.length; i += 1) {
      if (shown[order[i]].getBoundingClientRect().top <= shown[order[i - 1]].getBoundingClientRect().top) {
        problems.push(`${label}: the ${order[i]} chart not under the ${order[i - 1]} chart`);
      }
    }
    // The hot-water charges shaded on the boiler's water, where the day has them.
    if (options.charges && shown.water) {
      const shaded = members.filter((el) => el.localName === "rect" && el.classList.contains("charge") && inside(shown.water, el) && visible(el));
      if (!shaded.length) problems.push(`${label}: no hot-water charge shaded on the water chart (rect.charge)`);
    }

    // The hour marks — enough of them — and "now": apart, inside the card.
    const box = cardBox(host, own);
    const hourMarks = outermost(members.filter((el) => el.hasAttribute("data-hour-mark") && visible(el)));
    const nows = outermost(members.filter((el) => el.hasAttribute("data-now") && visible(el)));
    const marks = [...hourMarks, ...nows].map((el) => ({ text: words(el), r: extent(el) }));
    if (hourMarks.length < options.hourMarksMin) problems.push(`${label}: ${hourMarks.length} hour marks, under ${options.hourMarksMin}`);
    if (nows.length > 1) problems.push(`${label}: ${nows.length} "now" marks, not one`);
    for (const { text, r } of marks) {
      if (!text) problems.push(`${label}: an hour mark without text`);
      pastSides(label, `the hour mark "${text}"`, r, box);
    }
    for (let i = 0; i < marks.length; i += 1) {
      for (let j = i + 1; j < marks.length; j += 1) {
        const a = marks[i].r;
        const b = marks[j].r;
        if (!(a.top < b.bottom && b.top < a.bottom)) continue; // not on one row
        const gap = Math.max(b.left - a.right, a.left - b.right);
        if (gap < MIN_GAP) problems.push(`${label}: the hour marks "${marks[i].text}" and "${marks[j].text}" ${gap < 0 ? "overlap" : "touch"}`);
      }
    }

    momentLines(label, own, members, host);

    // The legend: a button for each line, tall enough, with its state.
    const buttons = members.filter((el) => el.localName === "button" && el.hasAttribute("data-series"));
    const legend = [];
    for (const [series, chartName] of Object.entries(SERIES)) {
      const found = buttons.filter((b) => b.getAttribute("data-series") === series && visible(b));
      const wanted = chartName !== "hot-water" || options.hotWater;
      if (wanted && !found.length) problems.push(`${label}: no legend button for ${series}`);
      if (!wanted && found.length) problems.push(`${label}: a legend button for ${series} without the tank's entities`);
      if (found.length > 1) problems.push(`${label}: ${found.length} legend buttons for ${series}, not one`);
      const button = found[0];
      if (!button) continue;
      const { width, height } = button.getBoundingClientRect();
      if (height < options.legendMinPx - 0.5) {
        problems.push(`${label}: the legend button ${series} ${Math.round(height)} px tall, under ${options.legendMinPx} px`);
      }
      if (width < options.legendMinPx - 0.5) {
        problems.push(`${label}: the legend button ${series} ${Math.round(width)} px wide, under ${options.legendMinPx} px`);
      }
      const pressed = button.getAttribute("aria-pressed");
      if (pressed !== "true" && pressed !== "false") {
        problems.push(`${label}: the legend button ${series} has aria-pressed=${JSON.stringify(pressed)}, not "true" or "false"`);
      }
      const home = own.find((c) => inside(c, button));
      if (home && home.getAttribute("data-chart") !== chartName) {
        problems.push(`${label}: the legend button ${series} in the ${home.getAttribute("data-chart")} chart, not the ${chartName} one`);
      }
      legend.push(series);
    }
    for (const button of buttons) {
      const series = button.getAttribute("data-series");
      if (CIRCUIT_SERIES.test(series)) {
        const home = own.find((c) => inside(c, button));
        if (!home || home.getAttribute("data-chart") !== "circuit") problems.push(`${label}: the legend button ${series} outside a circuit's chart`);
        continue;
      }
      if (!(series in SERIES)) problems.push(`${label}: a legend button for an unknown line "${series}"`);
    }

    // The lanes, each once, in the boiler's work.
    const lanes = members.filter((el) => el.hasAttribute("data-lane") && visible(el));
    for (const lane of LANES) {
      const found = outermost(lanes.filter((el) => el.getAttribute("data-lane") === lane));
      if (!found.length) problems.push(`${label}: no lane ${lane} (data-lane="${lane}")`);
      if (found.length > 1) problems.push(`${label}: ${found.length} lanes ${lane}, not one`);
      if (found.length && shown.work && !inside(shown.work, found[0])) problems.push(`${label}: the lane ${lane} outside the work chart`);
    }

    // Nothing scrolls sideways: in the chart, or a box around it.
    const around = [];
    for (let e = parentOf(host); e instanceof Element; e = parentOf(e)) around.push(e);
    for (const el of [host, ...members, ...around]) {
      const s = getComputedStyle(el);
      if ((s.overflowX === "auto" || s.overflowX === "scroll") && el.scrollWidth > el.clientWidth + TOLERANCE) {
        problems.push(`${label}: ${named(el)} scrolls sideways by ${el.scrollWidth - el.clientWidth} px`);
      }
    }

    out.push({
      index,
      label,
      legend,
      // A scrubber may be drawn see-through over the chart: it only needs a box.
      scrubber: members.some((el) => el.localName === "input" && el.type === "range" && el.getBoundingClientRect().width > 0),
    });
    index += 1;
  }
  pageScrolls();
  return { problems, groups: out };
}

/** What one legend button's clicks do: a click flips `aria-pressed` and hides its line, a second
 * brings both back. */
async function legendProblems(page, { index, label }, series) {
  const state = () => page.evaluate(inspectCharts, { what: "legend", group: index, series });
  const button = page.locator(`[data-e2e-group="${index}"] button[data-series="${series}"]`).first();
  const problems = [];
  const click = async () => {
    try {
      await button.click({ timeout: 5000 });
      await page.waitForTimeout(200);
      return true;
    } catch (error) {
      problems.push(`${label}: the legend button ${series} could not be clicked (${String(error.message).split("\n")[0]})`);
      return false;
    }
  };
  const before = await state();
  if (!(await click())) return problems;
  const after = await state();
  if (after.pressed === before.pressed) problems.push(`${label}: a click on the legend button ${series} left aria-pressed "${after.pressed}"`);
  // Hidden: its lines (by their data-line) all gone, else something its chart drew before no
  // longer drawn.
  const gone = (from, to) => {
    const rest = [...to];
    return from.some((item) => {
      const at = rest.indexOf(item);
      if (at < 0) return true;
      rest.splice(at, 1);
      return false;
    });
  };
  const hidden = before.marked ? before.markedShown > 0 && after.markedShown === 0 : gone(before.drawn, after.drawn);
  if (!hidden) problems.push(`${label}: a click on the legend button ${series} did not hide its line`);
  if (!(await click())) return problems;
  const back = await state();
  if (back.pressed !== before.pressed) problems.push(`${label}: a second click on the legend button ${series} did not bring aria-pressed back`);
  if (JSON.stringify(back.drawn) !== JSON.stringify(before.drawn)) problems.push(`${label}: a second click on the legend button ${series} did not show its line again`);
  return problems;
}

/**
 * The chart's checks in an open page: its layout, each legend button clicked twice, then a moment
 * picked in the middle of the scrubber and the moment lines checked again. `served`: whether the
 * dense day must have been drawn; `charges`: whether its hot-water charges must be shaded (the
 * dense day has three in any 24 h). Resolves to the problems found, each once.
 */
export async function chartProblems(page, { hotWater, served = true, charges = true, hourMarksMin = null }) {
  const problems = [];
  hourMarksMin ??= (page.viewportSize()?.width ?? 1280) < 600 ? HOUR_MARKS_MIN_PHONE : HOUR_MARKS_MIN;
  if (served) {
    const count = await page.evaluate(() => window.e2eChartDay?.served ?? 0);
    if (!count) problems.push("the dense day was not served: the chart drew something else");
  }
  const options = { hotWater, charges, hourMarksMin, legendMinPx: LEGEND_MIN_PX, requireMoment: false };
  const layout = await page.evaluate(inspectCharts, { ...options, what: "layout" });
  problems.push(...layout.problems);
  for (const group of layout.groups) {
    for (const series of group.legend) problems.push(...(await legendProblems(page, group, series)));
    if (!group.scrubber) {
      problems.push(`${group.label}: no scrubber (input type=range) to pick a moment`);
      continue;
    }
    const scrub = page.locator(`[data-e2e-group="${group.index}"] input[type=range]`).first();
    try {
      const middle = await scrub.evaluate((input) => String(Math.round((Number(input.min || 0) + Number(input.max || 100)) / 2)));
      await scrub.fill(middle, { timeout: 5000 });
      await page.waitForTimeout(300);
    } catch (error) {
      problems.push(`${group.label}: no moment could be picked on the scrubber (${String(error.message).split("\n")[0]})`);
    }
  }
  if (layout.groups.length) {
    const moment = await page.evaluate(inspectCharts, { ...options, what: "moment", requireMoment: true });
    problems.push(...moment.problems);
  }
  return [...new Set(problems)];
}

/** Waits until the dense day is read and the charts are drawn — or not, once that takes too long:
 * the checks then say what is missing. */
async function chartsDrawn(page) {
  await page.waitForFunction(() => (window.e2eChartDay?.served ?? 0) > 0, null, { timeout: 15000 }).catch(() => null);
  await page
    .waitForFunction(
      () => {
        const find = (root) => {
          if (root.querySelector("[data-chart]")) return true;
          for (const el of root.querySelectorAll("*")) if (el.shadowRoot && find(el.shadowRoot)) return true;
          return false;
        };
        return find(document);
      },
      null,
      { timeout: 8000 },
    )
    .catch(() => null);
  await page.waitForTimeout(600);
}

/**
 * One view with the dense day: opened at `width` on `url`, `ready` awaited, grown to its content;
 * `extra` (the suite's own checks), the layout checks (unless `layout: false`) and the chart's;
 * a screenshot of the whole view, and one of each group of charts beside it. Resolves to 1 where
 * a problem was found.
 */
export async function chartView(browser, { label, url, width, hotWater, ready, extra, layout = true, folder, name }) {
  const { page, errors } = await open(browser, width);
  const problems = [];
  try {
    await installChartDay(page, { hotWater });
    await page.goto(url);
    await ready(page);
    await chartsDrawn(page);
    await fit(page, width);
    if (extra) problems.push(...(await extra(page)));
    if (layout) problems.push(...(await checkLayout(page, width)));
    problems.push(...(await chartProblems(page, { hotWater })));
    const shot = await screenshot(page, folder, name);
    const groups = page.locator("[data-e2e-group]");
    for (let i = 0, n = await groups.count(); i < n; i += 1) {
      await groups
        .nth(i)
        .screenshot({ path: shot.replace(/\.png$/, `-chart${n > 1 ? `-${i + 1}` : ""}.png`), timeout: 5000 })
        .catch(() => null);
    }
    problems.push(...errors);
    report(label, problems, shot);
  } catch (error) {
    problems.push(...errors, `the view did not open: ${error.message.split("\n")[0]}`);
    report(label, problems);
  }
  await page.close();
  return problems.length ? 1 : 0;
}

/** The stretches a recorded series is "on", each [start, end] in s; one still on ends at `end`. */
function stretches(series, end) {
  const out = [];
  let from = null;
  for (const { s, lu } of series) {
    if (s === "on" && from == null) from = lu;
    else if (s !== "on" && from != null) {
      out.push([from, lu]);
      from = null;
    }
  }
  if (from != null) out.push([from, end]);
  return out;
}

/**
 * The dense day's own shape (fixtures/chart-day.js), what the checks above rely on: over 24 h,
 * about 40 heating burns of 10–30 min with the flow near 48 °C and the return about 8 K below it,
 * three hot-water charges with the flow near 63 °C, the tank between 42 and 48 °C with its
 * setpoint 47 °C, VT's call, the lanes, unknown and unavailable stretches; without hot water, no
 * tank. Pure: no browser. By default the 24 h to 14:20 on the browser's clock, a window that cuts
 * no charge (one cut at an end would count twice). Resolves to the problems found and a summary.
 */
export function dayProblems(endAt = new Date(2026, 11, 8, 14, 20).getTime()) {
  const problems = [];
  const end = Math.floor(endAt / 1000);
  const start = end - 86400;
  const day = chartDay({ start, end, hotWater: true });
  const numbers = (series, from, to) =>
    series.filter(({ s, lu }) => lu >= from && lu <= to && s !== "" && Number.isFinite(Number(s))).map(({ s }) => Number(s));
  const valueAt = (series, at) => {
    let found = null;
    for (const { s, lu } of series) if (lu <= at) found = s;
    return Number(found);
  };
  const median = (list) => [...list].sort((a, b) => a - b)[Math.floor(list.length / 2)];
  const burns = stretches(day.ch, end).filter(([a, b]) => a > start && b < end);
  if (burns.length < 35 || burns.length > 46) problems.push(`${burns.length} heating burns in 24 h, not about 40`);
  const minutes = burns.map(([a, b]) => (b - a) / 60);
  const regular = minutes.filter((m) => m >= 10 && m <= 30).length;
  if (regular < 0.85 * burns.length) problems.push(`${burns.length - regular} of ${burns.length} heating burns outside 10–30 min`);
  if (minutes.some((m) => m > 30)) problems.push(`a heating burn of ${Math.max(...minutes)} min, above 30`);
  const peak = median(burns.map(([a, b]) => Math.max(...numbers(day.flow, a, b))));
  if (!(peak >= 46 && peak <= 50)) problems.push(`the flow peaks at ${peak} °C in a burn, not about 48`);
  const gap = median(burns.map(([, b]) => valueAt(day.flow, b - 60) - valueAt(day.return, b - 60)));
  if (!(gap >= 6.5 && gap <= 9.5)) problems.push(`the return ${gap.toFixed(1)} K below the flow at a burn's end, not about 8`);
  const charges = stretches(day.dhw, end);
  if (charges.length !== 3) problems.push(`${charges.length} hot-water charges in 24 h, not 3`);
  for (const [a, b] of charges) {
    const top = Math.max(...numbers(day.flow, a, b));
    if (!(top >= 61 && top <= 65)) problems.push(`the flow at ${top} °C in a hot-water charge, not near 63`);
  }
  const tank = numbers(day.tank, start, end);
  if (Math.min(...tank) < 42 || Math.max(...tank) > 48) problems.push(`the tank from ${Math.min(...tank)} to ${Math.max(...tank)} °C, not within 42–48`);
  if (day.tank_setpoint.some(({ s }) => s !== "47" && s !== "unavailable")) problems.push("the tank's setpoint not 47 °C");
  for (const [role, state] of [
    ["flow", "unavailable"],
    ["tank", "unknown"],
    ["demand", "unavailable"],
    ["setpoint", "unknown"],
  ]) {
    if (!day[role].some(({ s }) => s === state)) problems.push(`no ${state} stretch in ${role}`);
  }
  for (const role of ["demand", "flame", "ch", "dhw"]) {
    if (!day[role].some(({ s }) => s === "on")) problems.push(`the lane ${role} never on`);
  }
  for (const [role, series] of Object.entries(day)) {
    if (!series.length || series[0].lu !== start) problems.push(`${role} has no state at the window's start`);
    if (series.some((item, i) => i > 0 && item.lu < series[i - 1].lu)) problems.push(`${role} not in time order`);
  }
  if (JSON.stringify(chartDay({ start, end })) !== JSON.stringify(day)) problems.push("the same window gives another day");
  const without = chartDay({ start, end, hotWater: false });
  if ("tank" in without || "tank_setpoint" in without) problems.push("the day without hot water has a tank");
  return { problems, summary: `${burns.length} heating burns, ${charges.length} hot-water charges, the flow at ${peak} °C in a burn` };
}

/** Runs `dayProblems` as a suite's line; 1 where the day is not what the checks rely on. */
export function runDaySelfTest() {
  const { problems, summary } = dayProblems();
  report(`the dense day for the Overview's chart (${summary})`, problems);
  return problems.length ? 1 : 0;
}
