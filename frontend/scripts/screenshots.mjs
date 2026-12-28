// Screenshots of the Boiler page on sample data (frontend/preview/index.html), in the Chromium
// scripts/bootstrap_browser.sh puts into .tools/: `npm run screenshots` after `npm run build`
// writes .tmp/screenshots/*.png and fails on any error in the page. The page and the built module
// are handed to the browser from disk; nothing is served on the network.
import { existsSync, mkdirSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";
import { CHART_DAY_MODULE, chartDayHook } from "../e2e/chart.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "../..");
const out = join(root, ".tmp/screenshots");
const libs = join(root, ".tools/chromium-libs/usr/lib/x86_64-linux-gnu");
const FILES = {
  "/index.html": join(here, "../preview/index.html"),
  "/vtherm-smart-boiler-panel.js": join(
    root,
    "custom_components/vtherm_smart_boiler/frontend/vtherm-smart-boiler-panel.js",
  ),
  "/translations/en.json": join(root, "custom_components/vtherm_smart_boiler/translations/en.json"),
  "/translations/pl.json": join(root, "custom_components/vtherm_smart_boiler/translations/pl.json"),
  // I27: the dense day the chart's views draw (e2e/chart.mjs).
  [CHART_DAY_MODULE]: join(here, "../e2e/fixtures/chart-day.js"),
};
const VIEWS = [
  { name: "desktop-pl", width: 1280, height: 720, query: "", scale: 2, settings: true, preview: true, ranges: true },
  { name: "desktop-pl-day", width: 1280, height: 720, query: "", scale: 1, replay: 120 },
  // I27: the Overview's three charts on a dense day (e2e/chart.mjs) — on a phone in Polish, on a
  // desktop in English, on a phone in the dark without the tank's entities —, the chart alone, and
  // played back to the middle of the day.
  { name: "phone-pl-chart-day", width: 390, height: 844, query: "", scale: 2, chartDay: "hot-water", replay: 360 },
  { name: "desktop-en-chart-day", width: 1280, height: 900, query: "?lang=en", scale: 1, chartDay: "hot-water", replay: 360 },
  { name: "phone-en-chart-day-dark-no-hot-water", width: 390, height: 844, query: "?lang=en&dark=1", scale: 2, chartDay: "none", replay: 360 },
  { name: "desktop-pl-burner", width: 1280, height: 720, query: "#burner", scale: 1, ranges: true },
  { name: "phone-en-burner-dark", width: 390, height: 844, query: "?lang=en&dark=1#burner", scale: 1, ranges: true },
  // I18.3–I18.4: the page's time range — yesterday and the last 7 days — on the Overview and the
  // Burner tab (the last 24 h: the views above), on a desktop and on a phone in both themes; the
  // range picked by its button (0 the last 24 h, 1 today, 2 yesterday, 3 the 7 days), the 7 days'
  // chart played back to a moment, a day picked on the Burner tab's bars, days of one's own.
  { name: "desktop-pl-range-yesterday", width: 1280, height: 900, query: "", scale: 1, range: 2 },
  { name: "desktop-en-range-7-days", width: 1280, height: 900, query: "?lang=en", scale: 1, range: 3, replay: 300 },
  { name: "phone-en-range-7-days-dark", width: 390, height: 844, query: "?lang=en&dark=1", scale: 1, range: 3 },
  { name: "phone-pl-range-yesterday", width: 390, height: 844, query: "", scale: 1, range: 2 },
  { name: "desktop-pl-burner-yesterday", width: 1280, height: 900, query: "#burner", scale: 1, range: 2 },
  { name: "desktop-en-burner-7-days", width: 1280, height: 900, query: "?lang=en#burner", scale: 1, range: 3, pickDay: true },
  { name: "phone-en-burner-7-days-dark", width: 390, height: 844, query: "?lang=en&dark=1#burner", scale: 1, range: 3 },
  { name: "phone-pl-burner-yesterday", width: 390, height: 844, query: "#burner", scale: 1, range: 2 },
  { name: "phone-pl-burner-own-days", width: 390, height: 844, query: "#burner", scale: 2, ownDays: true },
  { name: "desktop-pl-use", width: 1280, height: 720, query: "#use", scale: 1 },
  { name: "phone-pl-use-dark", width: 390, height: 844, query: "?dark=1#use", scale: 1 },
  { name: "desktop-pl-cards", width: 1280, height: 900, query: "?cards=1", scale: 1, cards: true },
  { name: "phone-en-cards-dark", width: 390, height: 844, query: "?lang=en&dark=1&cards=1", scale: 1, cards: true },
  // W63: the Analyses tab's three sub-tabs — the burner's starts (first; a day picked on its bars),
  // the energy signature with its result, with too few days under control, and without gas figures,
  // and the interface's restarts.
  { name: "desktop-pl-analyses", width: 1280, height: 900, query: "#analyses", scale: 2 },
  { name: "desktop-pl-analyses-day", width: 1280, height: 900, query: "#analyses", scale: 1, analysesDay: true },
  { name: "phone-pl-analyses", width: 390, height: 844, query: "#analyses", scale: 2 },
  { name: "phone-en-analyses-dark", width: 390, height: 844, query: "?lang=en&dark=1#analyses", scale: 1, analysesDay: true },
  { name: "desktop-pl-analyses-energy", width: 1280, height: 900, query: "#analyses", scale: 2, section: "energy" },
  { name: "phone-pl-analyses-energy", width: 390, height: 844, query: "#analyses", scale: 2, section: "energy" },
  { name: "desktop-en-analyses-energy-dark", width: 1280, height: 900, query: "?lang=en&dark=1#analyses", scale: 1, section: "energy" },
  { name: "desktop-en-analyses-user", width: 1280, height: 900, query: "?lang=en&user=1#analyses", scale: 1, section: "energy" },
  { name: "phone-pl-analyses-no-gas-dark", width: 390, height: 844, query: "?dark=1&gas=off#analyses", scale: 1, section: "energy" },
  { name: "desktop-pl-analyses-diagnostics", width: 1280, height: 900, query: "#analyses", scale: 2, section: "diagnostics" },
  { name: "phone-pl-analyses-diagnostics", width: 390, height: 844, query: "#analyses", scale: 2, section: "diagnostics" },
  { name: "desktop-pl-journal", width: 1280, height: 900, query: "#journal", scale: 1, zoom: true },
  { name: "desktop-en-journal-week", width: 1280, height: 900, query: "?lang=en#journal", scale: 1, week: true },
  { name: "phone-pl-journal-dark", width: 390, height: 844, query: "?dark=1#journal", scale: 1 },
  { name: "desktop-pl-status", width: 1280, height: 720, query: "#status", scale: 1, reset: true },
  { name: "phone-en-status-dark", width: 390, height: 844, query: "?lang=en&dark=1#status", scale: 1 },
  { name: "desktop-en-status-user", width: 1280, height: 720, query: "?lang=en&user=1#status", scale: 1 },
  // U4: Status and alarms in columns — two on a 1000-px screen, the breaks as lines there; three
  // on a wide one.
  { name: "tablet-pl-status", width: 1000, height: 900, query: "#status", scale: 1 },
  { name: "wide-en-status-dark", width: 1920, height: 1000, query: "?lang=en&dark=1#status", scale: 1 },
  // U4: the settings as the VTherm Dashboard shows them — framed, descriptions wrapped, a circuit
  // without a name named by its number and kind — on a desktop and on a phone in the dark.
  { name: "desktop-en-settings", width: 1280, height: 900, query: "?lang=en&settings=1", scale: 1, settingsView: true },
  { name: "phone-pl-settings-dark", width: 390, height: 844, query: "?dark=1&settings=1", scale: 1, settingsView: true },
  { name: "desktop-pl-between-burns", width: 1280, height: 600, query: "?flame=0", scale: 1 },
  { name: "phone-pl-dark", width: 390, height: 844, query: "?dark=1", scale: 1 },
  { name: "desktop-en-user", width: 1280, height: 600, query: "?lang=en&user=1", scale: 1 },
  { name: "desktop-pl-hot-water", width: 1280, height: 600, query: "?dhw=1", scale: 1 },
  { name: "desktop-en-combi-dark", width: 1280, height: 600, query: "?lang=en&combi=1&dark=1", scale: 1 },
  // F21: the schematic card in one narrow dashboard column, on a wide screen.
  { name: "column-340-en-combi", width: 900, height: 900, query: "?lang=en&combi=1&cards=1&column=340", scale: 2, cards: true, column: true },
  { name: "column-340-pl-pause", width: 900, height: 900, query: "?flame=0&cards=1&column=340", scale: 2, cards: true, column: true },
  { name: "column-420-pl-combi-hot-water", width: 900, height: 900, query: "?combi=1&dhw=1&cards=1&column=420", scale: 2, cards: true, column: true },
  { name: "column-420-en", width: 900, height: 900, query: "?lang=en&cards=1&column=420", scale: 2, cards: true, column: true },
  { name: "desktop-pl-one-circuit", width: 1280, height: 900, query: "?one=1", scale: 1 },
  // The owner, 2026-11-30: a circuit feeding radiators and underfloor split into two branches — on
  // a phone in the dark, in a narrow card where its emitters' names show at their smallest, with
  // four circuits on the page, and five in one wide card and on a phone.
  { name: "phone-pl-one-circuit-dark", width: 390, height: 844, query: "?one=1&dark=1", scale: 2 },
  { name: "column-520-en-one-circuit", width: 900, height: 900, query: "?lang=en&one=1&cards=1&column=520", scale: 2, cards: true, column: true },
  { name: "desktop-pl-four-circuits", width: 1280, height: 900, query: "?circuits=4", scale: 2 },
  { name: "wide-pl-five-circuits-dark", width: 1280, height: 1100, query: "?circuits=5&dark=1&cards=1&column=1200", scale: 1, cards: true, column: true },
  { name: "phone-en-five-circuits", width: 390, height: 844, query: "?lang=en&circuits=5", scale: 2 },
  // The owner, 2026-11-30: five circuits' names and how each is fed, on the page at 1280 px, where
  // they ran into each other, and in a card a little wider than one that lists them instead.
  { name: "desktop-pl-five-circuits", width: 1280, height: 900, query: "?circuits=5", scale: 2 },
  { name: "desktop-en-five-circuits-dark", width: 1280, height: 900, query: "?lang=en&circuits=5&dark=1", scale: 1 },
  { name: "column-520-pl-five-circuits", width: 900, height: 900, query: "?circuits=5&cards=1&column=520", scale: 2, cards: true, column: true },
  // The burner's modulation without its signal mapped: the card says where to map it.
  { name: "desktop-en-no-modulation", width: 1280, height: 900, query: "?lang=en&nomod=1", scale: 1 },
  // I14.12: the page's numbers changed on the curve card, the VT thresholds tile; a fresh entry
  // on the default curve.
  { name: "phone-en-dark-settings", width: 390, height: 844, query: "?lang=en&dark=1", scale: 2, preview: true, pace: true, thresholds: true },
  { name: "desktop-en-fresh", width: 1280, height: 900, query: "?lang=en&fresh=1", scale: 1, fresh: true, thresholds: true },
  // The owner's decision of 2026-11-30: a standard boiler without its manual's lowest water — "—".
  { name: "desktop-pl-no-lowest", width: 1280, height: 900, query: "?nolowest=1", scale: 1 },
  { name: "phone-en-no-lowest-dark", width: 390, height: 844, query: "?lang=en&dark=1&nolowest=1", scale: 2 },
  // I22.3: "Heat hot water now" as a request on the hot-water tile — ready (pressed, it shows the
  // request on), one on, on a phone in the dark, the charge it brought running and over, no charge
  // within the limit, cut short by a stop, a press refused as the boiler charges; and why the
  // setpoint's form is not shown: no entity picked, the entity unavailable, giving no range.
  { name: "desktop-pl-heat-now", width: 1280, height: 900, query: "?request=ready", scale: 1, heatNow: true },
  { name: "phone-en-heat-now-dark", width: 390, height: 844, query: "?lang=en&dark=1&request=on", scale: 1, heatNow: true },
  { name: "desktop-en-heat-now-charging", width: 1280, height: 900, query: "?lang=en&request=charging", scale: 1, heatNow: true },
  { name: "desktop-en-heat-now-started", width: 1280, height: 900, query: "?lang=en&request=started", scale: 1, heatNow: true },
  { name: "desktop-en-heat-now-no-charge", width: 1280, height: 900, query: "?lang=en&request=no_charge", scale: 1, heatNow: true },
  { name: "phone-pl-heat-now-stopped", width: 390, height: 844, query: "?request=stopped", scale: 1, heatNow: true },
  { name: "desktop-en-heat-now-refused", width: 1280, height: 900, query: "?lang=en&request=refused", scale: 1, heatNow: true },
  { name: "desktop-en-setpoint-none", width: 1280, height: 900, query: "?lang=en&setpoint=none", scale: 1, heatNow: true },
  { name: "phone-pl-setpoint-unavailable", width: 390, height: 844, query: "?setpoint=unavailable", scale: 1, heatNow: true },
  { name: "desktop-en-setpoint-norange", width: 1280, height: 900, query: "?lang=en&setpoint=norange", scale: 1, heatNow: true },
  // I14.13: Home Assistant in °F — the overview with the curve's numbers changed, the hot water
  // with "heat now", and a phone in the dark.
  { name: "desktop-en-fahrenheit", width: 1280, height: 900, query: "?lang=en&f=1", scale: 1, preview: true, pace: true },
  { name: "desktop-en-fahrenheit-heat-now", width: 1280, height: 900, query: "?lang=en&f=1&request=ready", scale: 1, heatNow: true },
  { name: "phone-en-fahrenheit-dark", width: 390, height: 844, query: "?lang=en&f=1&dark=1", scale: 1 },
  { name: "desktop-en-fahrenheit-status", width: 1280, height: 720, query: "?lang=en&f=1#status", scale: 1 },
  // The owner's report of 2026-11-30: on a phone, the status tab opened as the connection drops —
  // it waits for the connection, then shows; no error in red.
  { name: "phone-pl-status-reconnect", width: 390, height: 844, query: "?drop=1#status", scale: 1, drop: true },
  // I15 (decision 11, the pumps): the boiler's pump before the hot-water valve; radiators and
  // underfloor on separate circuits straight from the boiler (a pump before the underfloor only),
  // and each behind a mixer (a pump before each). One circuit feeding both, and a combi: above.
  { name: "desktop-pl-separate-circuits", width: 1280, height: 900, query: "?separate=1", scale: 1 },
  { name: "column-520-en-separate-circuits", width: 900, height: 900, query: "?lang=en&separate=1&cards=1&column=520", scale: 2, cards: true, column: true },
  { name: "desktop-en-mixed-circuits-dark", width: 1280, height: 900, query: "?lang=en&mixed=1&dark=1", scale: 1 },
  // I29: the floor behind a mixing valve the plugin runs — its tile, the words under the drawing,
  // its own chart and its valve's lane, on a desktop in English and on a phone in Polish in the
  // dark; its sensor among the signals.
  { name: "desktop-en-plugin-mixing", width: 1280, height: 900, query: "?lang=en&plugmix=1", scale: 1, replay: 300 },
  { name: "phone-pl-plugin-mixing-dark", width: 390, height: 844, query: "?plugmix=1&dark=1", scale: 2 },
  { name: "desktop-pl-plugin-mixing-status", width: 1280, height: 720, query: "?plugmix=1#status", scale: 1 },
  // F38: the valve control does not drive, in Polish at 1280 px — its state's words under the
  // drawing within three lines.
  { name: "desktop-pl-plugin-mixing-off", width: 1280, height: 900, query: "?plugmix=1&mixstate=off", scale: 1 },
  { name: "column-520-pl-mixed-circuits", width: 900, height: 900, query: "?mixed=1&cards=1&column=520", scale: 2, cards: true, column: true },
  // I15 (decision 12): the curve card with control off — where the curve stands now, the boiler's
  // own water beside it, and its own setpoints as the week's dots — and with control on.
  { name: "desktop-pl-control-off", width: 1280, height: 900, query: "?off=1", scale: 1, curve: true },
  { name: "phone-en-control-off-dark", width: 390, height: 844, query: "?lang=en&off=1&dark=1", scale: 2, curve: true },
  { name: "desktop-en-fahrenheit-control-off", width: 1280, height: 900, query: "?lang=en&f=1&off=1", scale: 1, curve: true },
  { name: "desktop-en-control-on", width: 1280, height: 900, query: "?lang=en", scale: 1, curve: true },
  // W30: marks past the chart's own range — 26 °C outdoors now and a −28 °C dot — stretch the
  // drawn axis to −30…+30; both inside the plot, nothing over the water axis' labels.
  { name: "desktop-en-summer-control-off", width: 1280, height: 900, query: "?lang=en&off=1&summer=1", scale: 1, curve: true },
  // I16.3: the rooms that cannot start the boiler by themselves, under VT's thresholds — on a
  // desktop, on a phone in the dark with a long room name, and judged by one threshold alone.
  { name: "desktop-pl-alone", width: 1280, height: 900, query: "?alone=1", scale: 1, alone: true },
  { name: "phone-en-alone-dark", width: 390, height: 844, query: "?lang=en&dark=1&alone=1", scale: 2, alone: true },
  { name: "phone-pl-alone-partial", width: 390, height: 844, query: "?alone=partial", scale: 2, alone: true },
  // I16.2: the why of an event, unfolded in the journal — on a desktop, then "Show on the chart";
  // on a phone in the dark, where the rooms' table scrolls inside the card; in °F.
  { name: "desktop-pl-journal-why", width: 1280, height: 900, query: "#journal", scale: 1, why: true, chart: true },
  { name: "phone-en-journal-why-dark", width: 390, height: 844, query: "?lang=en&dark=1#journal", scale: 2, why: true },
  { name: "phone-pl-journal-why-calling", width: 390, height: 844, query: "#journal", scale: 2, why: true, week: true },
  { name: "desktop-en-fahrenheit-journal-why", width: 1280, height: 900, query: "?lang=en&f=1#journal", scale: 1, why: true },
  // I16.4: frequent starts' why — VT's set-up named, the rooms in the calls, the starts by trigger —
  // on a desktop, and on a phone in the dark where both tables scroll inside the card.
  { name: "desktop-pl-journal-why-starts", width: 1280, height: 900, query: "#journal", scale: 1, why: "Częste starty" },
  { name: "phone-en-journal-why-starts-dark", width: 390, height: 844, query: "?lang=en&dark=1#journal", scale: 2, why: "Frequent starts" },
];

// The boiler's body and the tank in the drawing's units (schematic.ts, `drawSchematic`; the view box,
// read from the drawing, starts at y 70 and is as wide as what it holds, `viewBoxOf`).
const BOILER = { x1: 60, y1: 110, x2: 210, y2: 360 };
const TANK = { x1: 255, y1: 195, x2: 345, y2: 415 };

/** The texts in red the page shows ("[role=alert]"), through every shadow root; and whether
 * "[object Object]" shows anywhere. */
function alertsShown() {
  const alerts = [];
  let objectText = false;
  const walk = (root) => {
    for (const element of root.querySelectorAll("*")) {
      if (element.getAttribute("role") === "alert") alerts.push(element.textContent.trim());
      if (element.shadowRoot) {
        if (element.shadowRoot.textContent.includes("[object Object]")) objectText = true;
        walk(element.shadowRoot);
      }
    }
  };
  walk(document);
  return { alerts, objectText };
}

// Every schematic on the page: no two labels overlap, the boiler's state stays inside its body and
// clear of the flame, the words beside the drawing stay off the boiler and the tank, and none leaves
// the card or runs below the drawing. A word is measured by its text, a value by its badge, a
// circuit's name and how it is fed by their block, which cuts what does not fit; the badges sit on
// the pipes, so they may touch the boiler's edge. No label covers a pump (I15: the boiler's own
// pump sits on its supply, under the flow's badge before).
function schematicProblems({ BOILER, TANK }) {
  const all = (root, tag, found = []) => {
    for (const element of root.querySelectorAll("*")) {
      if (element.localName === tag) found.push(element);
      if (element.shadowRoot) all(element.shadowRoot, tag, found);
    }
    return found;
  };
  const meets = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5;
  const problems = [];
  for (const schematic of all(document, "vtherm-smart-boiler-schematic")) {
    const root = schematic.shadowRoot;
    const drawing = root.querySelector(".drawing");
    if (!drawing) continue;
    const d = drawing.getBoundingClientRect();
    const [vx, vy, vw] = drawing.querySelector("svg").getAttribute("viewBox").split(" ").map(Number);
    const s = d.width / vw;
    const box = (b) => ({ left: d.left + (b.x1 - vx) * s, right: d.left + (b.x2 - vx) * s, top: d.top + (b.y1 - vy) * s, bottom: d.top + (b.y2 - vy) * s });
    const boiler = box(BOILER);
    const obstacles = [boiler];
    if ([...root.querySelectorAll("path.coil")].some((path) => path.getAttribute("d"))) obstacles.push(box(TANK));
    const flame = root.querySelector("svg.flame").getBoundingClientRect();
    // Each pump's circle (schematic.ts draws each as "M<x − r> <y>a<r> …"), its stroke included.
    const pumps = [...(root.querySelector("path.pump")?.getAttribute("d") ?? "").matchAll(/M(-?[\d.]+) (-?[\d.]+)a([\d.]+)/g)].map(
      ([, x, y, r]) => {
        const [cx, cy, radius] = [Number(x) + Number(r), Number(y), Number(r) + 0.75];
        return box({ x1: cx - radius, x2: cx + radius, y1: cy - radius, y2: cy + radius });
      },
    );
    // Drawn at most 1.0 px a unit (schematic-card.ts, SCALE; the owner, 2026-12-13), never wider
    // than its box at that scale.
    const scale = 1.0;
    if (d.height > 500 * scale + 1) problems.push(`the drawing is ${Math.round(d.height)} px high`);
    if (d.width > vw * scale + 1) problems.push(`the drawing is ${Math.round(d.width)} px wide for a box ${vw} wide`);
    const host = schematic.getBoundingClientRect();
    const extent = (span) => {
      const words = span.classList.contains("text") || span.classList.contains("inside");
      if (!words || span.classList.contains("named")) return span.getBoundingClientRect();
      const range = document.createRange();
      range.selectNodeContents(span);
      return range.getBoundingClientRect();
    };
    const labels = [...drawing.querySelectorAll(":scope > span")]
      .filter((span) => getComputedStyle(span).display !== "none")
      .map((span) => ({
        text: span.textContent.trim(),
        inside: span.classList.contains("inside"),
        word: span.classList.contains("text"),
        rect: extent(span),
      }));
    labels.forEach((a, i) => {
      for (const b of labels.slice(i + 1)) if (meets(a.rect, b.rect)) problems.push(`"${a.text}" overlaps "${b.text}"`);
      if (a.rect.left < host.left || a.rect.right > host.right) problems.push(`"${a.text}" leaves the card`);
      if (a.rect.bottom > d.bottom + 0.5) problems.push(`"${a.text}" runs below the drawing`);
      if (pumps.some((pump) => meets(a.rect, pump))) problems.push(`"${a.text}" covers a pump`);
      if (a.inside) {
        const r = a.rect;
        if (r.left < boiler.left || r.right > boiler.right || r.top < boiler.top || r.bottom > boiler.bottom)
          problems.push(`"${a.text}" sticks out of the boiler`);
        if (meets(r, flame)) problems.push(`"${a.text}" overlaps the flame`);
      } else if (a.word && obstacles.some((o) => meets(a.rect, o))) {
        problems.push(`"${a.text}" overlaps the boiler or the tank`);
      }
    });
  }
  return problems;
}

// U4: Status and alarms — the breaks table within its card, nothing hidden behind a scroll, and no
// card more than 16 px below the one above it in its column (no gap beside a taller one).
function statusProblems() {
  const find = (root, tag) => {
    for (const element of root.querySelectorAll("*")) {
      if (element.localName === tag) return element;
      const inner = element.shadowRoot && find(element.shadowRoot, tag);
      if (inner) return inner;
    }
    return null;
  };
  const status = find(document, "vtherm-smart-boiler-status");
  if (!status) return ["no status view"];
  const root = status.shadowRoot;
  const problems = [];
  for (const scroll of root.querySelectorAll(".breaks .scroll")) {
    if (scroll.scrollWidth > scroll.clientWidth + 1) problems.push(`the breaks table is ${scroll.scrollWidth} px in ${scroll.clientWidth}`);
    const card = scroll.closest(".card").getBoundingClientRect();
    for (const cell of scroll.querySelectorAll("th, td")) {
      const r = cell.getBoundingClientRect();
      if (r.width && (r.left < card.left - 0.5 || r.right > card.right + 0.5)) problems.push(`"${cell.textContent.trim()}" leaves its card`);
    }
  }
  const cards = [...root.querySelectorAll(".grid > .card")].map((card) => card.getBoundingClientRect());
  for (const card of cards) {
    const above = cards.filter((other) => other !== card && Math.abs(other.left - card.left) < 1 && other.bottom <= card.top);
    const gap = above.length ? card.top - Math.max(...above.map((other) => other.bottom)) : 0;
    if (gap > 17) problems.push(`a card ${Math.round(gap)} px below the one above it`);
  }
  return problems;
}

// U4: the settings — each group a card, no text cut (wider than its box) and none leaving its card.
function settingsProblems() {
  const find = (root, tag) => {
    for (const element of root.querySelectorAll("*")) {
      if (element.localName === tag) return element;
      const inner = element.shadowRoot && find(element.shadowRoot, tag);
      if (inner) return inner;
    }
    return null;
  };
  const settings = find(document, "vtherm-smart-boiler-dashboard-settings");
  if (!settings) return ["no settings"];
  const root = settings.shadowRoot;
  const problems = [];
  const groups = [...root.querySelectorAll("section.group")];
  if (!groups.length) problems.push("no group");
  for (const group of groups) {
    const card = group.getBoundingClientRect();
    if (getComputedStyle(group).borderTopWidth === "0px") problems.push("a group without its frame");
    for (const text of group.querySelectorAll(".title, .summary, .description, .value")) {
      if (text.scrollWidth > text.clientWidth + 1) problems.push(`"${text.textContent.trim()}" is cut`);
      const r = text.getBoundingClientRect();
      if (r.width && (r.left < card.left - 0.5 || r.right > card.right + 0.5)) problems.push(`"${text.textContent.trim()}" leaves its card`);
    }
  }
  if (document.documentElement.scrollWidth > window.innerWidth) problems.push("the page is wider than the screen");
  return problems;
}

// I16.3: in the VT thresholds tile, each room that waited for the boiler is listed (the others
// folded, the owner of 2026-12-04), and
// its name, answer and wait neither overlap one another nor leave the tile.
function aloneProblems() {
  const find = (root, tag) => {
    for (const element of root.querySelectorAll("*")) {
      if (element.localName === tag) return element;
      const inner = element.shadowRoot && find(element.shadowRoot, tag);
      if (inner) return inner;
    }
    return null;
  };
  const tile = find(document, "vtherm-smart-boiler-vt-thresholds");
  if (!tile) return ["no VT thresholds tile"];
  const card = tile.shadowRoot.querySelector("section.card").getBoundingClientRect();
  const meets = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5;
  const items = [...tile.shadowRoot.querySelectorAll(".alone li")];
  const problems = items.length ? [] : ["no room listed"];
  for (const item of items) {
    const parts = [...item.querySelectorAll("span")].map((span) => ({ text: span.textContent.trim(), rect: span.getBoundingClientRect() }));
    parts.forEach((a, i) => {
      for (const b of parts.slice(i + 1)) if (meets(a.rect, b.rect)) problems.push(`"${a.text}" overlaps "${b.text}"`);
      if (a.rect.left < card.left - 0.5 || a.rect.right > card.right + 0.5) problems.push(`"${a.text}" leaves the tile`);
    });
  }
  return problems;
}

// I16.2: the why unfolded in the journal stays inside its card — its facts' names and values side
// by side without overlapping, the rooms' table in its own scrolling box — and the page no wider
// than the screen.
function whyProblems() {
  const find = (root, tag) => {
    for (const element of root.querySelectorAll("*")) {
      if (element.localName === tag) return element;
      const inner = element.shadowRoot && find(element.shadowRoot, tag);
      if (inner) return inner;
    }
    return null;
  };
  const journal = find(document, "vtherm-smart-boiler-journal");
  const why = journal?.shadowRoot.querySelector(".why");
  if (!why) return ["no why unfolded"];
  const meets = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5;
  const card = why.closest("section.card").getBoundingClientRect();
  const box = why.getBoundingClientRect();
  const problems = [];
  if (box.left < card.left - 0.5 || box.right > card.right + 0.5) problems.push("the why leaves its card");
  for (const row of why.querySelectorAll(".facts tr")) {
    const cells = [...row.children].map((cell) => ({ text: cell.textContent.trim(), rect: cell.getBoundingClientRect() }));
    cells.forEach((a, i) => {
      for (const b of cells.slice(i + 1)) if (meets(a.rect, b.rect)) problems.push(`"${a.text}" overlaps "${b.text}"`);
      if (a.rect.right > box.right + 0.5) problems.push(`"${a.text}" leaves the why`);
    });
  }
  const scrolls = [...why.querySelectorAll(".scroll")];
  if (!scrolls.length) problems.push("no rooms' table");
  for (const scroll of scrolls)
    if (scroll.getBoundingClientRect().right > box.right + 0.5) problems.push("a table leaves the why");
  if (document.documentElement.scrollWidth > window.innerWidth) problems.push("the page is wider than the screen");
  return problems;
}

// I18.3–I18.4: the range's picker and the cards that follow it — no two of the picker's buttons, of
// an axis's labels or of the days' buttons overlap, no word leaves its card, and the page is no
// wider than the screen. On the Overview the picker lies below the schematic and the curve and
// above the modulation and the chart it governs (the owner, 2026-12-05).
function rangeProblems() {
  const all = (root, tag, found = []) => {
    for (const element of root.querySelectorAll("*")) {
      if (element.localName === tag) found.push(element);
      if (element.shadowRoot) all(element.shadowRoot, tag, found);
    }
    return found;
  };
  const meets = (a, b) => a.left < b.right - 0.5 && b.left < a.right - 0.5 && a.top < b.bottom - 0.5 && b.top < a.bottom - 0.5;
  const shown = (element) => {
    const r = element.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  // A word is measured by its text, anything holding more by its box.
  const extent = (element) => {
    if (element.children.length) return element.getBoundingClientRect();
    const range = document.createRange();
    range.selectNodeContents(element);
    return range.getBoundingClientRect();
  };
  const problems = [];
  const apart = (elements, what) => {
    const boxes = elements
      .filter(shown)
      .map((element) => ({ name: element.textContent.trim().replace(/\s+/g, " "), rect: extent(element) }));
    boxes.forEach((a, i) => {
      for (const b of boxes.slice(i + 1)) if (meets(a.rect, b.rect)) problems.push(`${what}: "${a.name}" overlaps "${b.name}"`);
    });
  };
  const pickers = all(document, "vtherm-smart-boiler-range").filter(shown);
  if (!pickers.length) problems.push("no range picker shown");
  for (const overview of all(document, "vtherm-smart-boiler-overview").filter(shown)) {
    const picker = overview.shadowRoot.querySelector("vtherm-smart-boiler-range");
    if (!picker || !shown(picker)) continue;
    const p = picker.getBoundingClientRect();
    for (const part of ["schematic", "curve", "modulation", "timeline"]) {
      const host = overview.shadowRoot.querySelector(`vtherm-smart-boiler-${part}`);
      if (!host || !shown(host)) continue;
      const r = host.getBoundingClientRect();
      const above = part === "schematic" || part === "curve";
      if (above ? r.bottom > p.top + 0.5 : r.top < p.bottom - 0.5)
        problems.push(`the picker is not ${above ? "below" : "above"} the ${part}`);
    }
  }
  for (const picker of pickers) {
    const box = picker.getBoundingClientRect();
    const parts = [...picker.shadowRoot.querySelectorAll("button, label, .note, .hint")].filter(shown);
    apart(parts, "picker");
    for (const part of parts) {
      const r = part.getBoundingClientRect();
      if (r.left < box.left - 0.5 || r.right > box.right + 0.5) problems.push(`picker: "${part.textContent.trim()}" sticks out`);
    }
  }
  for (const tag of ["vtherm-smart-boiler-timeline", "vtherm-smart-boiler-modulation", "vtherm-smart-boiler-burner"]) {
    for (const host of all(document, tag).filter(shown)) {
      for (const card of host.shadowRoot.querySelectorAll("section.card")) {
        const c = card.getBoundingClientRect();
        for (const element of card.querySelectorAll("h3, p, span, button, dt, dd, .day-title, .muted")) {
          if (!shown(element) || !element.textContent.trim()) continue;
          const r = extent(element);
          if (r.left < c.left - 0.5 || r.right > c.right + 0.5)
            problems.push(`${tag}: "${element.textContent.trim().replace(/\s+/g, " ")}" leaves its card`);
        }
        for (const axis of card.querySelectorAll(".xaxis")) apart([...axis.children], `${tag}'s axis`);
        // I27: the Overview's chart's hour marks and its "now", wherever they stand.
        apart([...card.querySelectorAll("[data-hour-mark], [data-now]")], `${tag}'s hour marks`);
        for (const row of card.querySelectorAll(".day-picks")) apart([...row.children], `${tag}'s days`);
      }
    }
  }
  if (document.documentElement.scrollWidth > window.innerWidth) problems.push("the page is wider than the screen");
  return problems;
}

mkdirSync(out, { recursive: true });
const env = existsSync(libs)
  ? { ...process.env, LD_LIBRARY_PATH: [libs, process.env.LD_LIBRARY_PATH].filter(Boolean).join(":") }
  : process.env;
const browser = await chromium.launch({ env });
let failed = false;
// SHOTS=name,name… takes only those views (each name a view's, or the start of one's).
const only = (process.env.SHOTS ?? "").split(",").filter(Boolean);
for (const view of VIEWS.filter((v) => !only.length || only.some((name) => v.name.startsWith(name)))) {
  const page = await browser.newPage({
    viewport: { width: view.width, height: view.height },
    deviceScaleFactor: view.scale,
  });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
  await page.route("http://preview.local/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    const file = FILES[path];
    if (!file) return route.fulfill({ status: 404 });
    const contentType = path.endsWith(".js")
      ? "text/javascript"
      : path.endsWith(".json")
        ? "application/json"
        : "text/html";
    return route.fulfill({ path: file, contentType });
  });
  if (view.chartDay) {
    await page.addInitScript(chartDayHook, { hotWater: view.chartDay === "hot-water", module: CHART_DAY_MODULE });
  }
  await page.goto(`http://preview.local/index.html${view.query}`);
  if (view.drop) {
    await page.getByText("Ponowne łączenie z Home Assistant…").waitFor();
    await page.screenshot({ path: join(out, `${view.name}-waiting.png`), fullPage: true });
    const waiting = await page.evaluate(alertsShown);
    if (waiting.alerts.length || waiting.objectText) errors.push(`in red while reconnecting: ${JSON.stringify(waiting)}`);
    await page.evaluate(() => window.reconnect());
  }
  await page
    .locator(
      view.settingsView
        ? "vtherm-smart-boiler-dashboard-settings section.group[data-group=heating]"
        : view.query.includes("#burner")
        ? "vtherm-smart-boiler-burner .tiles"
        : view.query.includes("#use")
          ? "vtherm-smart-boiler-use .tiles"
          : view.query.includes("#status")
            ? "vtherm-smart-boiler-status .verdict"
            : view.query.includes("#journal")
              ? "vtherm-smart-boiler-journal .tracks"
              : view.query.includes("#analyses")
                ? "vtherm-smart-boiler-analyses .days-plot"
                : view.cards
                  ? "vtherm-smart-boiler-day-card vtherm-smart-boiler-timeline"
                  : "vtherm-smart-boiler-overview .hero",
    )
    .waitFor();
  if (view.chartDay) {
    // I27: the dense day read and drawn.
    await page.waitForFunction(() => (window.e2eChartDay?.served ?? 0) > 0, null, { timeout: 15000 });
    await page.waitForTimeout(600);
  }
  if (view.section) {
    // W63: a sub-tab of Analyses, picked by its button.
    const box = page.locator(`vtherm-smart-boiler-analyses .box[data-section="${view.section}"]`);
    await page.locator(`vtherm-smart-boiler-analyses button.section[data-section="${view.section}"]`).click();
    await box.waitFor();
    if (view.section === "energy") await box.locator("svg.signature, p.empty").first().waitFor();
    if (view.section === "diagnostics") await box.locator("vtherm-smart-boiler-gateway-health .card").waitFor();
  }
  if (view.analysesDay) {
    // W63: a day held on the bars: its text, and its hours in place of the average.
    await page.locator("vtherm-smart-boiler-analyses .day-col").nth(-3).click();
    console.log(`${view.name}: held`, (await page.locator("vtherm-smart-boiler-analyses .starts-line").textContent()).trim());
  }
  await page.waitForTimeout(300);
  await page.screenshot({ path: join(out, `${view.name}.png`), fullPage: true });
  if (view.chartDay) {
    const chart = page.locator("vtherm-smart-boiler-overview vtherm-smart-boiler-timeline");
    await chart.scrollIntoViewIfNeeded();
    await chart.screenshot({ path: join(out, `${view.name}-chart.png`) });
    for (const problem of await page.evaluate(rangeProblems)) errors.push(`chart: ${problem}`);
  }
  // I18.3–I18.4: a range picked by its button, on the tab shown; its screenshot in place of the
  // last 24 h's.
  const tab = view.query.includes("#burner") ? "vtherm-smart-boiler-burner" : "vtherm-smart-boiler-overview";
  if (view.range != null) {
    await page.locator(`${tab} vtherm-smart-boiler-range button.preset`).nth(view.range).click();
    await page.waitForTimeout(500);
    await page.screenshot({ path: join(out, `${view.name}.png`), fullPage: true });
    console.log(`${view.name}: picked`, (await page.locator(`${tab} vtherm-smart-boiler-range button.preset.on`).textContent()).trim());
    if (tab === "vtherm-smart-boiler-overview") {
      // The modulation's big number: the value now while the range ends now, the range's mean
      // while burning, named so, for one in the past (yesterday).
      const modulation = page.locator(`${tab} vtherm-smart-boiler-modulation`);
      const big = (await modulation.locator(".now").textContent()).trim().replace(/\s+/g, " ");
      console.log(`${view.name}: modulation's big number`, big);
      const past = view.range === 2;
      if ((await modulation.locator(".now .label").count()) !== (past ? 1 : 0))
        errors.push(`modulation: ${past ? "no mean named for a range in the past" : "a mean named for a range that ends now"}`);
      if ((await modulation.locator("dl > div").count()) !== (past ? 1 : 2))
        errors.push(`modulation: ${past ? "the mean repeated beside it" : "the highest and the mean not both beside it"}`);
      // The two cards that follow the range, on their own.
      for (const [part, file] of [["timeline", "chart"], ["modulation", "modulation"]]) {
        const card = page.locator(`${tab} vtherm-smart-boiler-${part}`);
        await card.scrollIntoViewIfNeeded();
        await card.screenshot({ path: join(out, `${view.name}-${file}.png`) });
      }
    }
  }
  if (view.ownDays) {
    // Days of one's own: the two lists open, the days picked, then shown.
    const picker = page.locator(`${tab} vtherm-smart-boiler-range`);
    await picker.locator("button.own").click();
    await picker.locator("select").first().selectOption({ index: 3 });
    await page.waitForTimeout(100);
    await picker.screenshot({ path: join(out, `${view.name}-picker.png`) });
    for (const problem of await page.evaluate(rangeProblems)) errors.push(`range: ${problem}`);
    await picker.locator("button[type=submit]").click();
    await page.waitForTimeout(500);
    await page.screenshot({ path: join(out, `${view.name}.png`), fullPage: true });
  }
  if (view.range != null || view.ranges || view.ownDays) {
    for (const problem of await page.evaluate(rangeProblems)) errors.push(`range: ${problem}`);
  }
  if (view.pickDay) {
    // A day picked on the bars opens its burns.
    await page.locator("vtherm-smart-boiler-burner button.day").nth(1).click();
    await page.locator("vtherm-smart-boiler-burner .strip").waitFor();
    await page.waitForTimeout(300);
    await page.screenshot({ path: join(out, `${view.name}-day.png`), fullPage: true });
    for (const problem of await page.evaluate(rangeProblems)) errors.push(`range: ${problem}`);
  }
  if (view.column) {
    await page.locator("vtherm-smart-boiler-schematic-card").screenshot({ path: join(out, `${view.name}-schematic.png`) });
  }
  for (const problem of await page.evaluate(schematicProblems, { BOILER, TANK })) errors.push(`schematic: ${problem}`);
  if (view.settingsView) {
    for (const problem of await page.evaluate(settingsProblems)) errors.push(`settings: ${problem}`);
    const circuits = await page.evaluate(() => {
      const settings = document.querySelector("vtherm-smart-boiler-dashboard-settings");
      return [...settings.shadowRoot.querySelectorAll('[data-item^="circuit_"] .title')].map((title) => title.textContent.trim());
    });
    console.log(`${view.name}: circuits named`, JSON.stringify(circuits));
  }
  if (view.query.includes("#status") && !view.drop) {
    for (const problem of await page.evaluate(statusProblems)) errors.push(`status: ${problem}`);
  }
  if (view.drop) {
    const shown = await page.evaluate(alertsShown);
    if (shown.alerts.length || shown.objectText) errors.push(`in red after reconnecting: ${JSON.stringify(shown)}`);
    if (await page.getByText("Ponowne łączenie z Home Assistant…").count()) errors.push("still reconnecting");
  }
  const pageWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  if (pageWidth > view.width) errors.push(`the page is ${pageWidth} px wide on a ${view.width} px screen`);
  if (view.settings) {
    // I11: control is switched in the plugin's settings; the page leads an administrator there.
    await page.locator("vtherm-smart-boiler-overview button.text").click();
    const path = await page.evaluate(() => window.location.pathname);
    console.log(`${view.name}: "Change in settings" leads to`, path);
  }
  if (view.cards) {
    const listed = await page.evaluate(() => window.customCards.map((card) => `${card.type}: ${card.name}`));
    console.log(`${view.name}: in the card picker`, JSON.stringify(listed));
  }
  if (view.week) {
    // The shared picker (plan-u-dashboard-ui.md, U3): 0 the last 24 h … 3 the 7 days, 4 the 14 days.
    await page.locator("vtherm-smart-boiler-journal vtherm-smart-boiler-range button.preset").nth(3).click();
    await page.waitForTimeout(200);
    await page.screenshot({ path: join(out, `${view.name}.png`), fullPage: true });
    await page.locator("vtherm-smart-boiler-journal section.card").first().screenshot({ path: join(out, `${view.name}-lanes.png`) });
  }
  if (view.zoom) {
    const tracks = page.locator("vtherm-smart-boiler-journal .tracks");
    const box = await tracks.boundingBox();
    await page.mouse.move(box.x + box.width * 0.3, box.y + 20);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width * 0.6, box.y + 40, { steps: 6 });
    await page.mouse.up();
    await page.waitForTimeout(200);
    await page.locator("vtherm-smart-boiler-journal section.card").first().screenshot({ path: join(out, `${view.name}-zoom.png`) });
  }
  if (view.reset) {
    await page.locator("vtherm-smart-boiler-status button.outline").first().click();
    await page.locator("vtherm-smart-boiler-status dialog[open]").waitFor();
    await page.screenshot({ path: join(out, `${view.name}-reset.png`) });
    await page.locator("vtherm-smart-boiler-status dialog button.primary").click();
    console.log(`${view.name}: confirmed, the button was pressed with`, JSON.stringify(await page.evaluate(() => window.lastCall)));
  }
  if (view.replay) {
    await page.locator("vtherm-smart-boiler-timeline input[type=range]").first().fill(String(view.replay));
    await page.waitForTimeout(200);
    await page.screenshot({ path: join(out, `${view.name}-replay.png`), fullPage: true });
    if (view.chartDay) {
      const chart = page.locator("vtherm-smart-boiler-overview vtherm-smart-boiler-timeline");
      await chart.scrollIntoViewIfNeeded();
      await chart.screenshot({ path: join(out, `${view.name}-replay-chart.png`) });
    }
  }
  if (view.preview) {
    await page.locator("vtherm-smart-boiler-curve button.outline").click();
    await page.locator("vtherm-smart-boiler-curve button.handle").waitFor();
    const handle = page.locator("vtherm-smart-boiler-curve button.handle");
    // The mouse reaches only what is on the screen: a taller part above can push the point below.
    await handle.scrollIntoViewIfNeeded();
    const box = await handle.boundingBox();
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.down();
    await page.mouse.move(box.x + box.width / 2 + 30, box.y + box.height / 2 - 40, { steps: 5 });
    await page.mouse.up();
    await page.waitForTimeout(200);
    if (view.pace) {
      // I14.12: the ramp, the third control, moved like a slider is.
      await page.locator("vtherm-smart-boiler-curve input[type=range]").nth(2).evaluate((input) => {
        input.value = "0.5";
        input.dispatchEvent(new Event("input", { bubbles: true }));
      });
      await page.waitForTimeout(100);
    }
    await page.locator("vtherm-smart-boiler-curve").screenshot({ path: join(out, `${view.name}-curve-preview.png`) });
    await page.locator("vtherm-smart-boiler-curve button.primary").first().click();
    await page.locator("vtherm-smart-boiler-curve dialog[open]").waitFor();
    await page.screenshot({ path: join(out, `${view.name}-curve-save.png`) });
    await page.locator("vtherm-smart-boiler-curve dialog button.primary").click();
    await page.waitForTimeout(200);
    console.log(`${view.name}: the curve was saved with`, JSON.stringify(await page.evaluate(() => window.lastSave)));
  }
  if (view.heatNow) {
    const tile = page.locator("vtherm-smart-boiler-hot-water section.card");
    await tile.screenshot({ path: join(out, `${view.name}-tile.png`) });
    if (view.query.includes("request=ready")) {
      await tile.getByRole("button", { name: /teraz|now/i }).last().click();
      await page.waitForTimeout(200);
      await tile.screenshot({ path: join(out, `${view.name}-asked.png`) });
      console.log(`${view.name}: hot water asked with`, JSON.stringify(await page.evaluate(() => window.lastStart)));
    }
  }
  if (view.curve) {
    // I15.2: the curve card alone, with control off or on.
    const card = page.locator("vtherm-smart-boiler-curve");
    await card.scrollIntoViewIfNeeded();
    await card.screenshot({ path: join(out, `${view.name}-curve.png`) });
  }
  if (view.fresh) {
    // I14.12: a fresh entry's curve is the default, shown as the curve in use.
    const card = page.locator("vtherm-smart-boiler-curve");
    await card.scrollIntoViewIfNeeded();
    await card.screenshot({ path: join(out, `${view.name}-curve-default.png`) });
  }
  if (view.thresholds) {
    // I14.12 (N30): VT's two thresholds; an administrator sets one through number.set_value.
    const tile = page.locator("vtherm-smart-boiler-vt-thresholds");
    await tile.scrollIntoViewIfNeeded();
    await tile.screenshot({ path: join(out, `${view.name}-vt-thresholds.png`) });
    if (await tile.locator("input").count()) {
      await tile.locator("input").first().fill("2");
      await tile.locator("button.set").first().click();
      await page.waitForTimeout(100);
      console.log(`${view.name}: VT's threshold set with`, JSON.stringify(await page.evaluate(() => window.lastCall)));
    }
  }
  if (view.why) {
    // The newest entry with a why — the long burn, or "rooms keep calling" over the week — unfolded;
    // or the one named (I16.4: frequent starts).
    const unfold = page.locator("vtherm-smart-boiler-journal button.unfold");
    const named = typeof view.why === "string" ? unfold.filter({ hasText: view.why }).first() : null;
    const which = named ?? (view.week ? unfold.last() : unfold.first());
    await which.scrollIntoViewIfNeeded();
    await which.click();
    await page.locator("vtherm-smart-boiler-journal .why").waitFor();
    await page.waitForTimeout(200);
    await page.locator("vtherm-smart-boiler-journal section.card").last().screenshot({ path: join(out, `${view.name}-list.png`) });
    await page.locator("vtherm-smart-boiler-journal .why").screenshot({ path: join(out, `${view.name}-why.png`) });
    for (const problem of await page.evaluate(whyProblems)) errors.push(`why: ${problem}`);
    const expanded = await which.getAttribute("aria-expanded");
    if (expanded !== "true") errors.push(`why: the button says aria-expanded=${expanded}`);
    if (view.chart) {
      await page.locator("vtherm-smart-boiler-journal button.to-chart").click();
      await page.locator("vtherm-smart-boiler-overview .hero").waitFor();
      await page.waitForTimeout(300);
      await page.screenshot({ path: join(out, `${view.name}-chart.png`), fullPage: true });
      const moment = await page.locator("vtherm-smart-boiler-timeline .time").textContent();
      if (!moment?.trim()) errors.push("why: the last 24 h show no moment after “Show on the chart”");
      console.log(`${view.name}: "Show on the chart" shows`, moment?.trim(), "at", await page.evaluate(() => location.hash || "#overview"));
    }
  }
  if (view.alone) {
    const tile = page.locator("vtherm-smart-boiler-vt-thresholds");
    await tile.scrollIntoViewIfNeeded();
    await tile.screenshot({ path: join(out, `${view.name}-vt-thresholds.png`) });
    for (const problem of await page.evaluate(aloneProblems)) errors.push(`rooms alone: ${problem}`);
  }
  if (errors.length) {
    failed = true;
    console.error(`${view.name}: errors in the page`, errors);
  } else {
    console.log(`${view.name}: no errors`);
  }
  await page.close();
}
await browser.close();
process.exit(failed ? 1 : 0);
