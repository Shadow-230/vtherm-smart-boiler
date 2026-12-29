// T2 — the plugin in the real VTherm Dashboard 0.5.2 (docs/en/development/plans/
// plan-u-dashboard-ui.md, U6 and "The automated tests"): the dashboard's own frontend, from its
// release unpacked by scripts/bootstrap_dashboard.sh, on the page's sample with a fake Home
// Assistant (harness/dashboard-host.js). Each view at 1280 and 390 px: no contribution the
// dashboard "could not show", no error in the page, no command left unanswered, the layout checks
// (checks.mjs), and the plugin's tab before "VT add-ons" (U5); a screenshot of each into
// .tmp/screenshots/dashboard/.
//
// Home Assistant's own elements (`ha-card`, `ha-selector`, `ha-button` …) are stand-ins here
// (harness/ha-stand-ins.js), so the dashboard and the plugin take the paths they take in Home
// Assistant; Home Assistant's own look is T4's, on the bench.
//
// Then the Overview's chart on a dense day (chart.mjs, I27), where the dashboard shows it: its
// Overview's widget "Last 24 h" — with and without the tank's entities — and the plugin's own
// Overview page. Then Boiler now on the dashboard's Overview in each case of W31 (now.mjs): its
// drawing's, status's and circuits' words.
//
// W38 (docs/en/development/plans/plan-w38-dashboard-modulation.md, "Browser tests"): the widget
// "Last 24 h" with the burner's modulation at its bottom where a modulation signal is picked, and
// as before where none is (`?nomod=1`), each light and dark (`?dark=1`), at the usual widths and at
// 360 px in Polish (`DAY_WIDTHS`); and the order of the Overview's parts on the dashboard's own tab
// kept — the range picker, the modulation, the timeline.
//
// W57 (docs/en/development/plans/plan-w57-dashboard-curve.md, "Tests"): the widget "Heating curve"
// between Boiler now and the last 24 h, inside the dashboard's box, no box of its own, no button,
// nothing cut, light and dark, at the usual widths and at 360 px; and not shown where the plugin
// has no curve sensor (`?nocurve=1` in the harness).
import { existsSync } from "node:fs";
import { join } from "node:path";
import { checkLayout, fit, localeQuery, open, report, screenshot, WIDTHS } from "./browser.mjs";
import { chartView } from "./chart.mjs";
import {
  SCHEMATIC_DRAWING_MAX_PX,
  SCHEMATIC_MAX_HEIGHT_PX,
  SCHEMATIC_WIDGET_DRAWING_MAX_PX,
  SCHEMATIC_WIDGET_MAX_HEIGHT_PX,
} from "./checks.mjs";
import { boilerBodyProblems, deepText, drawnWater, NOW_CASES, pageText, waterProblems, wordProblems } from "./now.mjs";
import { DASHBOARD_DIR, DASHBOARD_VERSION, pluginDeclaration } from "./server.mjs";
import {
  WATER_CIRCUITS,
  WATER_ROOM_CASES,
  WATER_VIEWS,
  circuitLineProblems,
  circuitLines,
  roomLineProblems,
  roomLines,
  waterMarkProblems,
  waterMarks,
  waterSentence,
  waterSentenceProblems,
} from "./waters.mjs";

/** The plugin's tab and its pages (src/dashboard/tab.ts, settings.ts), the dashboard's own tabs
 * and the thermostat overview's page (its bundle: `core.top.*`, `core.page.thermostat_overview`). */
const TAB = "vtherm_smart_boiler.tab";
/** Boiler now's element (src/dashboard/tags.ts). */
const BOILER_NOW = "vtherm-smart-boiler-dashboard-boiler-now";
/** The room card's element (src/dashboard/tags.ts, `ROOM_WIDGET_TAG`). */
const ROOM_WIDGET = "vtherm-smart-boiler-dashboard-room";
const ADD_ONS = "core_complements.top.complements";
const PAGES = ["overview", "burner", "analyses", "use", "analyses_energy", "analyses_diagnostics", "journal", "status", "settings"];
/** The pages of the menu that show one sub-tab of the page's tab Analyses each: what shows it has
 * drawn. */
const ANALYSES = "vtherm-smart-boiler-analyses";
const SECTIONS = {
  analyses: `${ANALYSES} div.box[data-section="burner"] .days-plot`,
  analyses_energy: `${ANALYSES} div.box[data-section="energy"] svg.signature`,
  analyses_diagnostics: `${ANALYSES} div.box[data-section="diagnostics"]`,
};
/** The menu's headings in order, each with the pages under it; "" for none (src/dashboard/tab.ts). */
const MENU = {
  en: [
    ["", ["Overview"]],
    ["Burner", ["Burner", "Burner activity"]],
    ["Energy", ["Use", "Energy signature"]],
    ["Diagnostics", ["Diagnostics", "Journal", "Status and alarms"]],
    ["Configuration", ["Settings"]],
  ],
  pl: [
    ["", ["Przegląd"]],
    ["Palnik", ["Palnik", "Praca palnika"]],
    ["Energia", ["Zużycie", "Sygnatura energetyczna"]],
    ["Diagnostyka", ["Diagnostyka", "Dziennik", "Stan i alarmy"]],
    ["Konfiguracja", ["Ustawienia"]],
  ],
};
/** The sample's circuits (frontend/preview/index.html): radiators and underfloor. */
const CIRCUITS = 2;

const VIEWS = [
  {
    name: "overview",
    path: "/vtherm",
    schematicMax: SCHEMATIC_WIDGET_MAX_HEIGHT_PX,
    drawingMax: SCHEMATIC_WIDGET_DRAWING_MAX_PX,
    tabs: true,
  },
  ...PAGES.map((page) => ({
    name: `boiler-${page}`,
    path: `/vtherm/${TAB}/${TAB}.${page}`,
    schematicMax: page === "overview" ? SCHEMATIC_MAX_HEIGHT_PX[CIRCUITS] : 0,
    drawingMax: page === "overview" ? SCHEMATIC_DRAWING_MAX_PX : 0,
    openSettings: page === "settings",
    // W38: the tab's Overview keeps its order: the range picker, the modulation, the timeline.
    order: page === "overview",
    // W63: one part of the analyses alone, without the row of sub-tabs.
    section: SECTIONS[page],
    // The menu by its headings, once: it is the same on every page.
    menu: page === "overview",
  })),
  { name: "thermostat-overview", path: "/vtherm/core.top.thermostats/vt_living_room/core.page.thermostat_overview" },
  { name: "configuration-settings", path: "/vtherm/core.top.configuration/vtherm_smart_boiler.settings", openSettings: true },
];

/** I27: the chart on the dense day (chart.mjs) where the dashboard shows it. They fail until the
 * three charts are built: before, no chart carries data-chart. */
const CHART_VIEWS = [
  { name: "i27-chart-day-widget", path: "/vtherm", hotWater: true },
  { name: "i27-chart-day-widget-no-hot-water", path: "/vtherm", hotWater: false },
  { name: "i27-chart-boiler-overview", path: `/vtherm/${TAB}/${TAB}.overview`, hotWater: true },
];

/** The widget "The last 24 h" (src/dashboard/tags.ts, `DAY_WIDGET_TAG`). */
const DAY_WIDGET = "vtherm-smart-boiler-dashboard-day";

/** W38: the widths the day views run at — the usual two and 360 px in Polish, the longer texts on a
 * narrow phone: the modulation card's figures and its axis are what wrap there, and 360 px is a
 * common phone width with about 30 px less for them than 390 px. `open` and `fit` take any width;
 * `browser.mjs`'s own list stays as it is. */
const DAY_WIDTHS = [...WIDTHS, { width: 360, lang: "pl", time: "", tag: " pl" }];

/** W38: the widget on the dashboard's Overview with the sample as it is (a modulation signal
 * picked) and with `?nomod=1` (none), each in the light theme and in the dark one (`?dark=1`). */
const DAY_VIEWS = [true, false].flatMap((modulation) =>
  [false, true].map((dark) => ({
    name: `day-${modulation ? "modulation" : "no-modulation"}-${dark ? "dark" : "light"}`,
    query: `${modulation ? "" : "&nomod=1"}${dark ? "&dark=1" : ""}`,
    modulation,
    dark,
  })),
);

/** What the dark theme of the sample (frontend/preview/index.html, `body.dark`) sets, as the browser
 * computes it: the heading's text colour (`--primary-text-color`). The dashboard's box around the
 * widget is the dashboard's own colour (0.5.2: `--vtherm-surface`, a mix over the card colour), so
 * it is not asserted. */
const DARK_HEADING = "rgb(225, 225, 225)";

/**
 * W38, in the page (handed to the browser whole, so it uses nothing from outside its body): what
 * the widget "The last 24 h" holds at its bottom, as the plan has it. `options`: `{ tag, modulation,
 * dark, title, darkHeading }` — the widget's element, whether a modulation signal is
 * picked, whether the dark theme is on, the card's title in the page's language, and the heading's
 * colour the dark theme sets. Returns the problems found, each a sentence.
 *
 * With the signal: one modulation card in the widget's Overview, after the timeline in the page
 * and below its bottom on the screen, inside the dashboard's box around the widget; with no box of
 * its own (no border, background, padding or shadow); its heading the plugin's, its line drawn;
 * the heading's colour the theme's text colour — in the dark theme the one of `body.dark`. Without
 * it: no modulation card, the timeline alone as before.
 */
export function dayWidgetProblems({ tag, modulation, dark, title, darkHeading }) {
  const problems = [];
  const deep = (node, test, found = []) => {
    if (node.shadowRoot) deep(node.shadowRoot, test, found);
    for (const el of node.querySelectorAll("*")) {
      if (test(el)) found.push(el);
      if (el.shadowRoot) deep(el.shadowRoot, test, found);
    }
    return found;
  };
  const named = (name) => (el) => el.localName === name;
  // The colour the browser computes for a theme variable of the page's body.
  const themed = (variable) => {
    const probe = document.createElement("div");
    probe.style.color = `var(${variable})`;
    document.body.append(probe);
    const colour = getComputedStyle(probe).color;
    probe.remove();
    return colour;
  };
  const inside = (box, el) => {
    for (let e = el; e; e = e.assignedSlot ?? e.parentElement ?? e.getRootNode().host) if (e === box) return true;
    return false;
  };

  const widgets = deep(document, named(tag));
  if (widgets.length !== 1) return [`expected one ${tag} on the Overview, found ${widgets.length}`];
  const widget = widgets[0];
  const timelines = deep(widget, named("vtherm-smart-boiler-timeline"));
  if (timelines.length !== 1) problems.push(`the widget holds ${timelines.length} timelines, not one`);
  const cards = deep(widget, named("vtherm-smart-boiler-modulation"));

  // The dashboard's box around the widget (`ha-card.widget` in the widget grid; the stand-in's).
  const boxes = deep(
    document,
    (el) =>
      ["ha-card", "div"].includes(el.localName) &&
      el.classList.contains("widget") &&
      el.getRootNode().host?.localName === "vtherm-widgets" &&
      inside(el, widget),
  );
  const box = boxes[0];
  // Its colour is the dashboard's own (0.5.2: `--vtherm-surface`, a mix over the card colour), not
  // checked here.
  if (!box) problems.push("the dashboard's box around the widget was not found");

  if (!modulation) {
    if (cards.length) problems.push(`${cards.length} modulation card(s) in the widget where no modulation signal is picked`);
    return problems;
  }

  if (cards.length !== 1) return [...problems, `expected one modulation card in the widget, found ${cards.length}`];
  const card = cards[0];
  const timeline = timelines[0];
  if (timeline) {
    if (!(timeline.compareDocumentPosition(card) & Node.DOCUMENT_POSITION_FOLLOWING)) {
      problems.push("the modulation card does not follow the timeline in the page");
    }
    const gap = card.getBoundingClientRect().top - timeline.getBoundingClientRect().bottom;
    if (gap < -1) problems.push(`the modulation card starts ${Math.round(-gap)} px above the timeline's bottom on the screen`);
  }
  if (box) {
    const overshoot = card.getBoundingClientRect().bottom - box.getBoundingClientRect().bottom;
    if (overshoot > 1) problems.push(`the modulation card reaches ${Math.round(overshoot)} px past the bottom of the widget's box`);
  }
  if (!card.hasAttribute("plain")) problems.push("the modulation card has no `plain`, so it draws a box of its own");
  const section = card.shadowRoot?.querySelector("section.card");
  if (!section) return [...problems, "the modulation card draws no card"];
  const s = getComputedStyle(section);
  const sides = ["Top", "Right", "Bottom", "Left"];
  const borders = sides.filter((side) => parseFloat(s[`border${side}Width`]) > 0);
  if (borders.length) problems.push(`the modulation card draws a border (${borders.join(", ")}) inside the widget`);
  if (!/^(transparent|rgba\(0, 0, 0, 0\))$/.test(s.backgroundColor) || s.backgroundImage !== "none") {
    problems.push(`the modulation card draws a background (${s.backgroundColor}) inside the widget`);
  }
  const padded = sides.filter((side) => parseFloat(s[`padding${side}`]) > 0);
  if (padded.length) problems.push(`the modulation card has padding (${padded.join(", ")}) inside the widget`);
  if (s.boxShadow !== "none") problems.push(`the modulation card draws a shadow (${s.boxShadow}) inside the widget`);

  const heading = section.querySelector("h3");
  if (!heading) problems.push("the modulation card has no heading");
  else {
    const said = (heading.textContent ?? "").replace(/\s+/g, " ").trim();
    if (said !== title) problems.push(`the modulation card's heading is "${said}", not "${title}"`);
    const colour = getComputedStyle(heading).color;
    if (colour !== themed("--primary-text-color")) {
      problems.push(`the modulation card's heading is ${colour}, not the theme's text colour ${themed("--primary-text-color")}`);
    }
    if (dark && colour !== darkHeading) problems.push(`in the dark theme the modulation card's heading is ${colour}, not ${darkHeading}`);
  }
  const lines = [...section.querySelectorAll("path.line")];
  if (!lines.some((line) => /\d/.test(line.getAttribute("d") ?? ""))) problems.push("the modulation card draws no line");
  return problems;
}

/** W57: the widget "Heating curve" (src/dashboard/tags.ts, `CURVE_WIDGET_TAG`) and its neighbours. */
const CURVE_WIDGET = "vtherm-smart-boiler-dashboard-curve";

/** W57: the widget on the dashboard's Overview in the light theme and the dark one, and in a house
 * with no curve sensor (`?nocurve=1`, the harness): the widget is not shown there. */
const CURVE_VIEWS = [
  { name: "curve-light", query: "", dark: false, present: true },
  { name: "curve-dark", query: "&dark=1", dark: true, present: true },
  { name: "curve-none", query: "&nocurve=1", dark: false, present: false },
];

/**
 * W57, in the page (handed to the browser whole): what the plan has for the curve's widget on the
 * Overview. `options`: `{ tag, present, dark, title, darkHeading, boilerNow, day }` — the widget's
 * element, whether the widget is to be shown (a house with a curve), whether the dark theme is on, the card's title in the
 * page's language, the heading's colour the dark theme sets, and the elements of Boiler now and of
 * the last 24 h. Returns the problems found, each a sentence.
 *
 * Shown: one widget, between Boiler now and the last 24 h on the screen, inside the dashboard's box
 * around it; the page's curve card in it with `plain` and `view-only` and no box of its own (no
 * border, background, padding or shadow); its heading the plugin's, in the theme's text colour; the
 * chart drawn; no button, slider, handle, dialog or link anywhere in it; nothing cut — the chart,
 * the legend and the list of settings inside the box on the sides and at the bottom, no sideways
 * scroll; no "NaN" or "undefined" in its words. Not shown: none of it, and the neighbours stay.
 */
export function curveWidgetProblems({ tag, present, dark, title, darkHeading, boilerNow, day }) {
  const problems = [];
  const deep = (node, test, found = []) => {
    if (node.shadowRoot) deep(node.shadowRoot, test, found);
    for (const el of node.querySelectorAll("*")) {
      if (test(el)) found.push(el);
      if (el.shadowRoot) deep(el.shadowRoot, test, found);
    }
    return found;
  };
  const named = (name) => (el) => el.localName === name;
  const themed = (variable) => {
    const probe = document.createElement("div");
    probe.style.color = `var(${variable})`;
    document.body.append(probe);
    const colour = getComputedStyle(probe).color;
    probe.remove();
    return colour;
  };
  const inside = (box, el) => {
    for (let e = el; e; e = e.assignedSlot ?? e.parentElement ?? e.getRootNode().host) if (e === box) return true;
    return false;
  };
  const rect = (el) => el.getBoundingClientRect();

  const widgets = deep(document, named(tag));
  const neighbours = [boilerNow, day].map((tag) => deep(document, named(tag)));
  if (neighbours.some((list) => list.length !== 1)) {
    problems.push(`expected one Boiler now and one last 24 h on the Overview, found ${neighbours.map((list) => list.length).join(" and ")}`);
  }
  if (!present) {
    if (widgets.length) problems.push(`the curve's widget is shown ${widgets.length} time(s) where the plugin has no curve sensor`);
    return problems;
  }
  if (widgets.length !== 1) return [...problems, `expected one ${tag} on the Overview, found ${widgets.length}`];
  const widget = widgets[0];

  // Between Boiler now and the last 24 h, as the owner's order of the page's Overview.
  const [[now], [last]] = neighbours;
  if (now && rect(widget).top < rect(now).bottom - 1) problems.push("the curve's widget is not below Boiler now on the screen");
  if (last && rect(last).top < rect(widget).bottom - 1) problems.push("the last 24 h is not below the curve's widget on the screen");

  // The dashboard's box around the widget (`ha-card.widget` in the widget grid; the stand-in's).
  const box = deep(
    document,
    (el) =>
      ["ha-card", "div"].includes(el.localName) &&
      el.classList.contains("widget") &&
      el.getRootNode().host?.localName === "vtherm-widgets" &&
      inside(el, widget),
  )[0];
  if (!box) problems.push("the dashboard's box around the curve's widget was not found");

  const cards = deep(widget, named("vtherm-smart-boiler-curve"));
  if (cards.length !== 1) return [...problems, `expected one curve card in the widget, found ${cards.length}`];
  const card = cards[0];
  if (!card.hasAttribute("plain")) problems.push("the curve card has no `plain`, so it draws a box of its own");
  if (!card.hasAttribute("view-only")) problems.push("the curve card has no `view-only`, so it offers changes");
  const section = card.shadowRoot?.querySelector("section.card");
  if (!section) return [...problems, "the curve card draws no card"];
  const s = getComputedStyle(section);
  const sides = ["Top", "Right", "Bottom", "Left"];
  const borders = sides.filter((side) => parseFloat(s[`border${side}Width`]) > 0);
  if (borders.length) problems.push(`the curve card draws a border (${borders.join(", ")}) inside the widget`);
  if (!/^(transparent|rgba\(0, 0, 0, 0\))$/.test(s.backgroundColor) || s.backgroundImage !== "none") {
    problems.push(`the curve card draws a background (${s.backgroundColor}) inside the widget`);
  }
  const padded = sides.filter((side) => parseFloat(s[`padding${side}`]) > 0);
  if (padded.length) problems.push(`the curve card has padding (${padded.join(", ")}) inside the widget`);
  if (s.boxShadow !== "none") problems.push(`the curve card draws a shadow (${s.boxShadow}) inside the widget`);

  const headings = [...section.querySelectorAll("h3")];
  if (headings.length !== 1) problems.push(`the curve card has ${headings.length} headings, not one`);
  else {
    const said = (headings[0].textContent ?? "").replace(/\s+/g, " ").trim();
    if (said !== title) problems.push(`the curve card's heading is "${said}", not "${title}"`);
    const colour = getComputedStyle(headings[0]).color;
    if (colour !== themed("--primary-text-color")) {
      problems.push(`the curve card's heading is ${colour}, not the theme's text colour ${themed("--primary-text-color")}`);
    }
    if (dark && colour !== darkHeading) problems.push(`in the dark theme the curve card's heading is ${colour}, not ${darkHeading}`);
  }

  // It only shows: nothing to press, slide, drag, open or follow, anywhere in the widget.
  for (const [what, test] of [
    ["button", (el) => el.localName === "button" || el.getAttribute("role") === "button"],
    ["slider", (el) => el.localName === "input" || el.getAttribute("role") === "slider"],
    ["handle", (el) => el.classList.contains("handle")],
    ["dialog", (el) => el.localName === "dialog"],
    ["link", (el) => el.localName === "a"],
  ]) {
    const found = deep(widget, test);
    if (found.length) problems.push(`the curve's widget holds ${found.length} ${what}(s) where it only shows`);
  }

  // The chart: its line drawn, the legend and the list of the settings there.
  const lines = [...section.querySelectorAll("path.line")];
  if (!lines.some((line) => /\d/.test(line.getAttribute("d") ?? ""))) problems.push("the curve card draws no curve");
  for (const part of [".plot", ".legend", "dl"]) {
    if (!section.querySelector(part)) problems.push(`the curve card has no ${part}`);
  }

  // Nothing cut: every part inside the box on the sides and at the bottom; no sideways scroll.
  if (box) {
    const outer = rect(box);
    for (const part of [...section.querySelectorAll(".plot-wrap, .legend, dl, .where, .limit-label, .xaxis > span")]) {
      const r = rect(part);
      if (!r.width && !r.height) continue;
      if (r.left < outer.left - 1 || r.right > outer.right + 1) {
        problems.push(`the curve card's ${part.className || part.localName} is cut on a side of the widget's box`);
      }
      if (r.bottom > outer.bottom + 1) problems.push(`the curve card's ${part.className || part.localName} reaches past the bottom of the widget's box`);
    }
    if (rect(card).bottom > outer.bottom + 1) problems.push("the curve card reaches past the bottom of the widget's box");
  }
  if (widget.scrollWidth > widget.clientWidth + 1) problems.push("the curve's widget scrolls sideways");
  const said = (section.textContent ?? "").replace(/\s+/g, " ");
  const raw = said.match(/NaN|undefined|\[object|Infinity/);
  if (raw) problems.push(`the curve card says "${raw[0]}"`);
  return problems;
}

/**
 * W38, in the page (handed to the browser whole): the Overview's parts keep their order where the
 * widget is not the one showing them — the range picker, then the modulation, then the timeline,
 * by their places in the markup and on the screen — and the modulation keeps its own box (no
 * `plain`). One of each must be on the view. Returns the problems found, each a sentence.
 */
export function overviewOrderProblems() {
  const problems = [];
  const deep = (node, test, found = []) => {
    if (node.shadowRoot) deep(node.shadowRoot, test, found);
    for (const el of node.querySelectorAll("*")) {
      if (test(el)) found.push(el);
      if (el.shadowRoot) deep(el.shadowRoot, test, found);
    }
    return found;
  };
  // The Boiler page keeps every view mounted and hides the others (`hidden`): only the overview
  // that is shown counts — not hidden, with a box of some size.
  const shown = deep(document, (el) => {
    if (el.localName !== "vtherm-smart-boiler-overview" || el.hasAttribute("hidden")) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  });
  if (shown.length !== 1) return [`expected one Overview shown, found ${shown.length}`];
  const tags = ["vtherm-smart-boiler-range", "vtherm-smart-boiler-modulation", "vtherm-smart-boiler-timeline"];
  const found = tags.map((tag) => deep(shown[0], (el) => el.localName === tag));
  tags.forEach((tag, i) => {
    if (found[i].length !== 1) problems.push(`expected one ${tag} on the Overview, found ${found[i].length}`);
  });
  if (problems.length) return problems;
  const [range, modulation, timeline] = found.map((list) => list[0]);
  const follows = (a, b) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
  if (!follows(range, modulation)) problems.push("the modulation comes before the range picker in the Overview's markup");
  if (!follows(modulation, timeline)) problems.push("the timeline comes before the modulation in the Overview's markup");
  const top = (el) => el.getBoundingClientRect().top;
  const bottom = (el) => el.getBoundingClientRect().bottom;
  if (top(modulation) < bottom(range) - 1) problems.push("the modulation is not below the range picker on the screen");
  if (top(timeline) < bottom(modulation) - 1) problems.push("the timeline is not below the modulation on the screen");
  if (modulation.hasAttribute("plain")) problems.push("the modulation has lost its box here (`plain` is set)");
  return problems;
}

/** Whether the dashboard is unpacked here, else why not. */
export function dashboardMissing() {
  return existsSync(join(DASHBOARD_DIR, ".sha256"))
    ? null
    : `the VTherm Dashboard ${DASHBOARD_VERSION} is not in .tools/vtherm_dashboard/${DASHBOARD_VERSION}: run scripts/env.sh scripts/bootstrap_dashboard.sh`;
}

/** Waits until every command asked has its answer, and none came for half a second. */
async function quiet(page) {
  await page.waitForFunction(() => window.harness !== undefined, null, { timeout: 15000 });
  let still = 0;
  let last = -1;
  for (let i = 0; i < 150 && still < 5; i += 1) {
    await page.waitForTimeout(100);
    const { pending, asked } = await page.evaluate(() => ({ pending: window.harness.pending, asked: window.harness.asked.length }));
    still = pending === 0 && asked === last ? still + 1 : 0;
    last = asked;
  }
  await page.waitForTimeout(300);
}

/** What the dashboard says of the plugin and of each contribution it mounted. */
function dashboardProblems(pluginId) {
  const problems = [];
  const registry = globalThis.VThermUiPluginRegistry;
  if (!registry?.isRegistered(pluginId)) problems.push(`the plugin ${pluginId} did not register`);
  const walk = (root) => {
    for (const el of root.querySelectorAll("*")) {
      if (el.localName === "vtherm-contribution" && el.failure !== undefined) {
        problems.push(`the dashboard could not show ${el.contributionId}: ${el.failure}`);
      }
      if (el.shadowRoot) walk(el.shadowRoot);
    }
  };
  walk(document);
  const unknown = [...new Set(window.harness?.unknown ?? [])];
  if (unknown.length) problems.push(`commands the harness does not answer: ${unknown.join(", ")}`);
  return problems;
}

/** The top bar's tabs, by the address each leads to. */
function topTabs() {
  const bar = document.querySelector("vtherm-dashboard-panel")?.shadowRoot?.querySelector("vtherm-top-bar");
  return [...(bar?.shadowRoot?.querySelectorAll("nav a") ?? [])].map((link) => new URL(link.href).pathname.split("/")[2] ?? "");
}

/** In the page: the left menu's headings in order, each with the names of the pages under it. */
function menuSections(nav) {
  const found = [];
  let heading = "";
  for (const el of nav.children) {
    if (el.localName === "h2") heading = el.textContent.trim();
    else if (el.localName === "ul" || el.localName === "ha-list-base") {
      // The name's own text: what the dashboard adds beside it for a screen reader is an element.
      const own = (name) => [...name.childNodes].filter((node) => node.nodeType === Node.TEXT_NODE).map((node) => node.data).join("");
      const names = [...el.querySelectorAll("a .title, [slot=headline]")].map((name) => own(name).trim());
      found.push([heading, names]);
      heading = "";
    }
  }
  return found;
}

/** Runs T2; resolves to the number of views with problems. */
export async function runDashboard(browser, origin) {
  const { id } = pluginDeclaration();
  let failed = 0;
  for (const { width, lang, time, tag } of WIDTHS) {
    for (const view of VIEWS) {
      const label = `T2 ${view.name} at ${width} px${tag}`;
      const { page, errors } = await open(browser, width);
      const problems = [];
      try {
        await page.goto(`${origin}${view.path}?dashboard=1&${localeQuery({ lang, time })}`);
        await quiet(page);
        if (view.openSettings) {
          // Every group of the settings opened, its fields and their descriptions shown.
          const heads = page.locator("vtherm-smart-boiler-dashboard-settings div.item > button.head[aria-expanded=false]");
          for (let n = await heads.count(); n > 0; n -= 1) await heads.first().click();
          await page.waitForTimeout(300);
        }
        if (view.section) {
          await page.locator(view.section).waitFor({ timeout: 15000 });
          if (await page.locator(`${ANALYSES} nav.sections`).count()) problems.push("the row of sub-tabs is drawn, though the menu names them");
          if ((await page.locator(`${ANALYSES} div.box`).count()) !== 1) problems.push("more than one part of the analyses in the page");
        }
        await fit(page, width);
        problems.push(...(await page.evaluate(dashboardProblems, id)));
        problems.push(
          ...(await checkLayout(page, width, { circuits: CIRCUITS, schematicMax: view.schematicMax, drawingMax: view.drawingMax })),
        );
        if (view.tabs) {
          const tabs = await page.evaluate(topTabs);
          const ours = tabs.indexOf(TAB);
          const addOns = tabs.indexOf(ADD_ONS);
          if (ours < 0) problems.push(`the plugin's tab is not in the top bar (${tabs.join(", ")})`);
          else if (addOns >= 0 && ours !== addOns - 1) problems.push(`the plugin's tab is not right before "VT add-ons": ${tabs.join(", ")}`);
        }
        // W38: the tab's Overview keeps its order: the range picker, the modulation, the timeline.
        if (view.order) problems.push(...(await page.evaluate(overviewOrderProblems)));
        const shot = await screenshot(page, "dashboard", `${view.name}-${width}${tag.replaceAll(" ", "-")}`);
        if (view.menu) {
          const menu = page.locator("vtherm-side-menu nav");
          if (!(await menu.count())) await page.locator(".menu-button").first().click(); // a phone's drawer
          await menu.waitFor({ timeout: 15000 });
          const found = await menu.evaluate(menuSections);
          const wanted = MENU[lang];
          if (JSON.stringify(found) !== JSON.stringify(wanted)) problems.push(`the menu is ${JSON.stringify(found)}, not ${JSON.stringify(wanted)}`);
          await screenshot(page, "dashboard", `boiler-menu-${width}${tag.replaceAll(" ", "-")}`);
        }
        problems.push(...errors);
        report(label, problems, shot);
      } catch (error) {
        problems.push(...errors, `the view did not open: ${error.message.split("\n")[0]}`);
        report(label, problems);
      }
      if (problems.length) failed += 1;
      await page.close();
    }
  }
  // W38: the widget "The last 24 h" with and without the modulation at its bottom, light and dark.
  for (const { width, lang, time, tag } of DAY_WIDTHS) {
    for (const view of DAY_VIEWS) {
      const label = `T2 ${view.name} at ${width} px${tag}`;
      const { page, errors } = await open(browser, width);
      const problems = [];
      try {
        await page.goto(`${origin}/vtherm?dashboard=1&${localeQuery({ lang, time })}${view.query}`);
        await quiet(page);
        await fit(page, width);
        problems.push(...(await page.evaluate(dashboardProblems, id)));
        problems.push(
          ...(await checkLayout(page, width, {
            circuits: CIRCUITS,
            schematicMax: SCHEMATIC_WIDGET_MAX_HEIGHT_PX,
            drawingMax: SCHEMATIC_WIDGET_DRAWING_MAX_PX,
          })),
        );
        const title = pageText(lang, "modulation.title");
        problems.push(
          ...(await page.evaluate(dayWidgetProblems, {
            tag: DAY_WIDGET,
            modulation: view.modulation,
            dark: view.dark,
            title,
            darkHeading: DARK_HEADING,
          })),
        );
        if (!view.modulation) {
          // Without a signal the widget is as it was: neither the card's title nor its "not picked".
          const shown = (await page.evaluate(deepText, DAY_WIDGET)) ?? "";
          for (const key of ["modulation.title", "modulation.not_mapped"]) {
            if (shown.includes(pageText(lang, key))) problems.push(`the widget shows "${pageText(lang, key)}" where no modulation signal is picked`);
          }
        }
        const shot = await screenshot(page, "dashboard", `${view.name}-${width}${tag.replaceAll(" ", "-")}`);
        problems.push(...errors);
        report(label, problems, shot);
      } catch (error) {
        problems.push(...errors, `the view did not open: ${error.message.split("\n")[0]}`);
        report(label, problems);
      }
      if (problems.length) failed += 1;
      await page.close();
    }
  }
  // W57: the widget "Heating curve" between Boiler now and the last 24 h, light and dark, at the
  // usual widths and at 360 px in Polish; and not there where the plugin has no curve sensor.
  for (const { width, lang, time, tag } of DAY_WIDTHS) {
    for (const view of CURVE_VIEWS) {
      const label = `T2 ${view.name} at ${width} px${tag}`;
      const { page, errors } = await open(browser, width);
      const problems = [];
      try {
        await page.goto(`${origin}/vtherm?dashboard=1&${localeQuery({ lang, time })}${view.query}`);
        await quiet(page);
        await fit(page, width);
        problems.push(...(await page.evaluate(dashboardProblems, id)));
        problems.push(
          ...(await checkLayout(page, width, {
            circuits: CIRCUITS,
            schematicMax: SCHEMATIC_WIDGET_MAX_HEIGHT_PX,
            drawingMax: SCHEMATIC_WIDGET_DRAWING_MAX_PX,
          })),
        );
        problems.push(
          ...(await page.evaluate(curveWidgetProblems, {
            tag: CURVE_WIDGET,
            present: view.present,
            dark: view.dark,
            title: pageText(lang, "curve.title"),
            darkHeading: DARK_HEADING,
            boilerNow: BOILER_NOW,
            day: DAY_WIDGET,
          })),
        );
        const shot = await screenshot(page, "dashboard", `${view.name}-${width}${tag.replaceAll(" ", "-")}`);
        problems.push(...errors);
        report(label, problems, shot);
      } catch (error) {
        problems.push(...errors, `the view did not open: ${error.message.split("\n")[0]}`);
        report(label, problems);
      }
      if (problems.length) failed += 1;
      await page.close();
    }
  }
  for (const { width, lang, time, tag } of WIDTHS) {
    for (const nowCase of NOW_CASES) {
      const label = `T2 boiler-${nowCase.name} at ${width} px${tag}`;
      const { page, errors } = await open(browser, width);
      const problems = [];
      try {
        await page.goto(`${origin}/vtherm?dashboard=1&${localeQuery({ lang, time })}${nowCase.query}`);
        await quiet(page);
        await fit(page, width);
        problems.push(...(await page.evaluate(dashboardProblems, id)));
        problems.push(
          ...(await checkLayout(page, width, {
            circuits: CIRCUITS,
            schematicMax: SCHEMATIC_WIDGET_MAX_HEIGHT_PX,
            drawingMax: SCHEMATIC_WIDGET_DRAWING_MAX_PX,
          })),
        );
        const said = { ...nowCase, words: [...nowCase.words, ...(nowCase.widgetWords ?? [])] };
        problems.push(...wordProblems(said, await page.evaluate(deepText, BOILER_NOW), lang));
        problems.push(...waterProblems(nowCase, await page.evaluate(drawnWater, BOILER_NOW)));
        // W45: the boiler's words stay inside its body, not cut.
        problems.push(...((await page.evaluate(boilerBodyProblems, BOILER_NOW)) ?? []));
        const shot = await screenshot(page, "dashboard", `boiler-${nowCase.name}-${width}${tag.replaceAll(" ", "-")}`);
        problems.push(...errors);
        report(label, problems, shot);
      } catch (error) {
        problems.push(...errors, `the view did not open: ${error.message.split("\n")[0]}`);
        report(label, problems);
      }
      if (problems.length) failed += 1;
      await page.close();
    }
  }
  // W32 step 11: the house with water by callers (harness/waters.js) in Boiler now on the
  // dashboard's Overview — the circuits' lines of water, the marks of whose water is set or held,
  // the sentence of it — each case, at both widths, the calling one dark too.
  for (const { width, lang, time, tag } of WIDTHS) {
    for (const view of WATER_VIEWS) {
      const label = `T2 boiler-${view.name} at ${width} px${tag}`;
      const { page, errors } = await open(browser, width);
      const problems = [];
      try {
        await page.goto(`${origin}/vtherm?dashboard=1&${localeQuery({ lang, time })}${view.query}`);
        await quiet(page);
        await fit(page, width);
        problems.push(...(await page.evaluate(dashboardProblems, id)));
        problems.push(
          ...(await checkLayout(page, width, {
            circuits: WATER_CIRCUITS,
            schematicMax: SCHEMATIC_WIDGET_MAX_HEIGHT_PX,
            drawingMax: SCHEMATIC_WIDGET_DRAWING_MAX_PX,
          })),
        );
        problems.push(...waterMarkProblems(view.case, await page.evaluate(waterMarks, BOILER_NOW), lang));
        problems.push(...circuitLineProblems(await page.evaluate(circuitLines, BOILER_NOW), lang));
        problems.push(...waterSentenceProblems(view.case, await page.evaluate(waterSentence, BOILER_NOW), lang));
        problems.push(...((await page.evaluate(boilerBodyProblems, BOILER_NOW)) ?? []));
        const shot = await screenshot(page, "dashboard", `boiler-${view.name}-${width}${tag.replaceAll(" ", "-")}`);
        problems.push(...errors);
        report(label, problems, shot);
      } catch (error) {
        problems.push(...errors, `the view did not open: ${error.message.split("\n")[0]}`);
        report(label, problems);
      }
      if (problems.length) failed += 1;
      await page.close();
    }
  }
  // The room card ("This room and the boiler") of each of the house's two thermostats: the living
  // room on the hall's curve of its own, the bedroom on the main curve — the water of its own, the
  // boiler's water now for it or for others, and, where VT gives none for the bedroom, that said.
  // The answers are the `zone` command's own (fixtures zone-waters_<case>-<thermostat>.json).
  for (const { width, lang, time, tag } of WIDTHS) {
    for (const thermostat of ["vt_living_room", "vt_bedroom"]) {
      for (const water of WATER_ROOM_CASES) {
        const label = `T2 room-waters-${water}-${thermostat} at ${width} px${tag}`;
        const { page, errors } = await open(browser, width);
        const problems = [];
        try {
          await page.goto(
            `${origin}/vtherm/core.top.thermostats/${thermostat}/core.page.thermostat_overview?dashboard=1&${localeQuery({ lang, time })}&waters=${water}`,
          );
          await quiet(page);
          await page.locator(ROOM_WIDGET).first().waitFor({ timeout: 15000 });
          await fit(page, width);
          problems.push(...(await page.evaluate(dashboardProblems, id)));
          problems.push(...(await checkLayout(page, width, { circuits: WATER_CIRCUITS })));
          problems.push(...roomLineProblems(thermostat, water, await page.evaluate(roomLines, ROOM_WIDGET), lang));
          const shot = await screenshot(page, "dashboard", `room-waters-${water}-${thermostat}-${width}${tag.replaceAll(" ", "-")}`);
          problems.push(...errors);
          report(label, problems, shot);
        } catch (error) {
          problems.push(...errors, `the view did not open: ${error.message.split("\n")[0]}`);
          report(label, problems);
        }
        if (problems.length) failed += 1;
        await page.close();
      }
    }
  }
  for (const { width, lang, time, tag } of WIDTHS) {
    for (const view of CHART_VIEWS) {
      failed += await chartView(browser, {
        label: `T2 ${view.name} at ${width} px${tag}`,
        url: `${origin}${view.path}?dashboard=1&${localeQuery({ lang, time })}`,
        width,
        hotWater: view.hotWater,
        ready: quiet,
        extra: (page) => page.evaluate(dashboardProblems, id),
        folder: "dashboard",
        name: `${view.name}-${width}${tag.replaceAll(" ", "-")}`,
      });
    }
  }
  return failed;
}
