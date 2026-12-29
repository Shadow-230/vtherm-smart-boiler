// T3 — the plugin's own Boiler page (docs/en/development/plans/plan-u-dashboard-ui.md, "The
// automated tests"): the page on its sample (frontend/preview/index.html, the one `npm run
// screenshots` draws), each of its views at 1280 and 390 px, with the layout checks T2 runs
// (checks.mjs) and no error in the page; the overview with the sample's two circuits, one, and
// four, each schematic within its bound. A screenshot of each into .tmp/screenshots/page/. Then
// the Overview's chart on a dense day (chart.mjs, I27): on the page with and without the tank's
// entities, and on the card of a dashboard of one's own. Then the Overview in each case of W31
// (now.mjs): the drawing's and the status's words. W38: the Overview keeps its order — the range
// picker, the modulation, the timeline — whatever the dashboard's widget does with its own.
import { checkLayout, fit, localeQuery, open, report, screenshot, WIDTHS } from "./browser.mjs";
import { chartView } from "./chart.mjs";
import { SCHEMATIC_DRAWING_MAX_PX, SCHEMATIC_MAX_HEIGHT_PX } from "./checks.mjs";
import { overviewOrderProblems } from "./dashboard.mjs";
import { boilerBodyProblems, deepText, drawnWater, NOW_CASES, statusReasonProblems, waterProblems, wordProblems } from "./now.mjs";
import {
  WATER_CIRCUITS,
  WATER_VIEWS,
  curveRowProblems,
  waterMarkProblems,
  waterMarks,
  waterSentence,
  waterSentenceProblems,
} from "./waters.mjs";

/** The page's views (src/panel.ts, `TABS`), each with what shows it has drawn its data, as
 * scripts/screenshots.mjs waits for them. */
const TABS = {
  overview: "vtherm-smart-boiler-overview .hero",
  burner: "vtherm-smart-boiler-burner .tiles",
  use: "vtherm-smart-boiler-use .tiles",
  analyses: "vtherm-smart-boiler-analyses .days-plot",
  journal: "vtherm-smart-boiler-journal .tracks",
  status: "vtherm-smart-boiler-status .verdict",
};

/** W63: the Analyses tab's other two sub-tabs — the button that shows each, and what shows its box
 * has drawn. The Diagnostics box can be empty until the gateway card has something to say, so it
 * is waited for as present, not as visible. */
const ANALYSES = "vtherm-smart-boiler-analyses";
const SECTIONS = {
  energy: { button: `${ANALYSES} button.section[data-section="energy"]`, wait: `${ANALYSES} svg.signature`, state: "visible" },
  diagnostics: {
    button: `${ANALYSES} button.section[data-section="diagnostics"]`,
    wait: `${ANALYSES} div.box[data-section="diagnostics"]:not([hidden])`,
    state: "attached",
  },
};

const VIEWS = [
  ...Object.keys(TABS).map((tab) => ({ name: tab, tab, query: "", circuits: 2 })),
  { name: "analyses-energy", tab: "analyses", query: "", circuits: 2, section: "energy" },
  { name: "analyses-diagnostics", tab: "analyses", query: "", circuits: 2, section: "diagnostics" },
  // The preview's ?one=1: one circuit; ?circuits=4: four.
  { name: "overview-one-circuit", tab: "overview", query: "&one=1", circuits: 1 },
  { name: "overview-four-circuits", tab: "overview", query: "&circuits=4", circuits: 4 },
];

/** I27: the Overview's three charts on the dense day (chart.mjs) — the page, the page without the
 * tank's entities, and the card "Boiler: last 24 h" on a dashboard of one's own (the preview's
 * ?cards=1, where its cards stand side by side at different heights: the layout checks are the
 * page's own views'). They fail until the three charts are built: before, no chart carries
 * data-chart. */
const CHART_VIEWS = [
  { name: "i27-chart", query: "#overview", wait: TABS.overview, hotWater: true, layout: true },
  { name: "i27-chart-no-hot-water", query: "#overview", wait: TABS.overview, hotWater: false, layout: true },
  { name: "i27-chart-card", query: "&cards=1", wait: "vtherm-smart-boiler-day-card", hotWater: true, layout: false },
];

/** Runs T3; resolves to the number of views with problems. */
export async function runPage(browser, origin) {
  let failed = 0;
  for (const { width, lang, time, tag } of WIDTHS) {
    for (const view of VIEWS) {
      const label = `T3 ${view.name} at ${width} px${tag}`;
      const { page, errors } = await open(browser, width);
      const problems = [];
      try {
        await page.goto(`${origin}/index.html?${localeQuery({ lang, time })}${view.query}#${view.tab}`);
        await page.locator(TABS[view.tab]).waitFor({ timeout: 15000 });
        if (view.section) {
          // W63: a sub-tab of the Analyses tab: its button clicked, then its box shown.
          const section = SECTIONS[view.section];
          await page.locator(section.button).click();
          await page.locator(section.wait).waitFor({ state: section.state, timeout: 15000 });
        }
        await page.waitForTimeout(600);
        await fit(page, width);
        const overview = view.tab === "overview";
        const schematicMax = overview ? SCHEMATIC_MAX_HEIGHT_PX[view.circuits] : 0;
        const drawingMax = overview ? SCHEMATIC_DRAWING_MAX_PX : 0;
        problems.push(...(await checkLayout(page, width, { circuits: view.circuits, schematicMax, drawingMax })));
        // W38: the Overview keeps its order: the range picker, the modulation, the timeline.
        if (overview) problems.push(...(await page.evaluate(overviewOrderProblems)));
        const shot = await screenshot(page, "page", `${view.name}-${width}${tag.replaceAll(" ", "-")}`);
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
      const label = `T3 ${nowCase.name} at ${width} px${tag}`;
      const { page, errors } = await open(browser, width);
      const problems = [];
      try {
        await page.goto(`${origin}/index.html?${localeQuery({ lang, time })}${nowCase.query}#overview`);
        await page.locator(TABS.overview).waitFor({ timeout: 15000 });
        await page.waitForTimeout(600);
        await fit(page, width);
        problems.push(
          ...(await checkLayout(page, width, { circuits: 2, schematicMax: SCHEMATIC_MAX_HEIGHT_PX[2], drawingMax: SCHEMATIC_DRAWING_MAX_PX })),
        );
        const overviewText = await page.evaluate(deepText, "vtherm-smart-boiler-overview");
        problems.push(...wordProblems(nowCase, overviewText, lang));
        // W46: the status's reasons, in the plugin's own words: the hold says `vt_off_held`, not `demand`.
        problems.push(...statusReasonProblems(nowCase, overviewText, lang));
        problems.push(...waterProblems(nowCase, await page.evaluate(drawnWater, "vtherm-smart-boiler-overview")));
        // W45: the boiler's words stay inside its body, not cut.
        problems.push(...((await page.evaluate(boilerBodyProblems, "vtherm-smart-boiler-overview")) ?? []));
        const shot = await screenshot(page, "page", `${nowCase.name}-${width}${tag.replaceAll(" ", "-")}`);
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
  // W32 step 11: the house with water by callers (harness/waters.js) — radiators on the main
  // curve, a hall on a curve of its own, a ground floor whose floor room has a fixed water, a
  // second circuit the boiler mixes — each case of whose water the boiler gives, at both widths
  // (the phone in Polish), the calling one dark too: the marks of whose water it is, set or held
  // in different words, the sentence of it, no mark elsewhere, and the layout checks at four circuits.
  for (const { width, lang, time, tag } of WIDTHS) {
    for (const view of WATER_VIEWS) {
      const label = `T3 ${view.name} at ${width} px${tag}`;
      const { page, errors } = await open(browser, width);
      const problems = [];
      try {
        await page.goto(`${origin}/index.html?${localeQuery({ lang, time })}${view.query}#overview`);
        await page.locator(TABS.overview).waitFor({ timeout: 15000 });
        await page.waitForTimeout(600);
        await fit(page, width);
        problems.push(
          ...(await checkLayout(page, width, {
            circuits: WATER_CIRCUITS,
            schematicMax: SCHEMATIC_MAX_HEIGHT_PX[4],
            drawingMax: SCHEMATIC_DRAWING_MAX_PX,
          })),
        );
        problems.push(...((await page.evaluate(curveRowProblems, "vtherm-smart-boiler-overview")) ?? ["the curve's settings are not on the page"]));
        problems.push(...waterMarkProblems(view.case, await page.evaluate(waterMarks, "vtherm-smart-boiler-overview"), lang));
        problems.push(...waterSentenceProblems(view.case, await page.evaluate(waterSentence, "vtherm-smart-boiler-overview"), lang));
        problems.push(...((await page.evaluate(boilerBodyProblems, "vtherm-smart-boiler-overview")) ?? []));
        const shot = await screenshot(page, "page", `${view.name}-${width}${tag.replaceAll(" ", "-")}`);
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
        label: `T3 ${view.name} at ${width} px${tag}`,
        url: `${origin}/index.html?${localeQuery({ lang, time })}${view.query}`,
        width,
        hotWater: view.hotWater,
        layout: view.layout,
        ready: (page) => page.locator(view.wait).first().waitFor({ timeout: 15000 }),
        folder: "page",
        name: `${view.name}-${width}${tag.replaceAll(" ", "-")}`,
      });
    }
  }
  return failed;
}
