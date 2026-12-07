// T3 — the plugin's own Boiler page (docs/en/development/plans/plan-dashboard-ui.md, "The
// automated tests"): the page on its sample (frontend/preview/index.html, the one `npm run
// screenshots` draws), each of its views at 1280 and 390 px, with the layout checks T2 runs
// (checks.mjs) and no error in the page; the overview with the sample's two circuits, one, and
// four, each schematic within its bound. A screenshot of each into .tmp/screenshots/page/.
import { checkLayout, fit, localeQuery, open, report, screenshot, WIDTHS } from "./browser.mjs";
import { SCHEMATIC_DRAWING_MAX_PX, SCHEMATIC_MAX_HEIGHT_PX } from "./checks.mjs";

/** The page's views (src/panel.ts, `TABS`), each with what shows it has drawn its data, as
 * scripts/screenshots.mjs waits for them. */
const TABS = {
  overview: "vtherm-smart-boiler-overview .hero",
  burner: "vtherm-smart-boiler-burner .tiles",
  use: "vtherm-smart-boiler-use .tiles",
  analyses: "vtherm-smart-boiler-analyses .calendar",
  journal: "vtherm-smart-boiler-journal .tracks",
  status: "vtherm-smart-boiler-status .verdict",
};

const VIEWS = [
  ...Object.keys(TABS).map((tab) => ({ name: tab, tab, query: "", circuits: 2 })),
  // The preview's ?one=1: one circuit; ?circuits=4: four.
  { name: "overview-one-circuit", tab: "overview", query: "&one=1", circuits: 1 },
  { name: "overview-four-circuits", tab: "overview", query: "&circuits=4", circuits: 4 },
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
        await page.waitForTimeout(600);
        await fit(page, width);
        const overview = view.tab === "overview";
        const schematicMax = overview ? SCHEMATIC_MAX_HEIGHT_PX[view.circuits] : 0;
        const drawingMax = overview ? SCHEMATIC_DRAWING_MAX_PX : 0;
        problems.push(...(await checkLayout(page, width, { circuits: view.circuits, schematicMax, drawingMax })));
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
  return failed;
}
