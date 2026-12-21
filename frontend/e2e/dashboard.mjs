// T2 — the plugin in the real VTherm Dashboard 0.4.0 (docs/en/development/plans/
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
import { boilerBodyProblems, deepText, drawnWater, NOW_CASES, waterProblems, wordProblems } from "./now.mjs";
import { DASHBOARD_DIR, DASHBOARD_VERSION, pluginDeclaration } from "./server.mjs";

/** The plugin's tab and its pages (src/dashboard/tab.ts, settings.ts), the dashboard's own tabs
 * and the thermostat overview's page (its bundle: `core.top.*`, `core.page.thermostat_overview`). */
const TAB = "vtherm_smart_boiler.tab";
/** Boiler now's element (src/dashboard/tags.ts). */
const BOILER_NOW = "vtherm-smart-boiler-dashboard-boiler-now";
const ADD_ONS = "core_complements.top.complements";
const PAGES = ["overview", "burner", "use", "analyses", "journal", "status", "settings"];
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
        problems.push(...wordProblems(nowCase, await page.evaluate(deepText, BOILER_NOW), lang));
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
