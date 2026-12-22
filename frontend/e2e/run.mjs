// The browser tests (docs/en/development/plans/plan-u-dashboard-ui.md, U7): `npm run e2e:dashboard`
// (T2, the plugin in the real VTherm Dashboard), `npm run e2e:page` (T3, the Boiler page), `npm
// run e2e` (both). They read the modules `npm run build` writes beside the plugin, so build
// first. Each skips, saying why, where what it needs is missing — Chromium
// (scripts/bootstrap_browser.sh), the dashboard (scripts/bootstrap_dashboard.sh) — unless
// E2E_REQUIRED=1 (CI), which fails then. The layout checks and the chart's (chart.mjs, I27) run
// first on purpose-made defects (selftest.mjs); the dense day the chart's views draw is checked
// on its shape before any browser (chart.mjs, `dayProblems`). Exit code 1 when a view has a
// problem.
//
// Usage: node e2e/run.mjs [dashboard] [page]
import { launch } from "./browser.mjs";
import { runDaySelfTest } from "./chart.mjs";
import { dashboardMissing, runDashboard } from "./dashboard.mjs";
import { runPage } from "./page.mjs";
import { runSelfTest } from "./selftest.mjs";
import { serve } from "./server.mjs";

const SUITES = { dashboard: runDashboard, page: runPage };
const asked = process.argv.slice(2);
const unknown = asked.filter((name) => !(name in SUITES));
if (unknown.length) {
  console.error(`unknown suite(s): ${unknown.join(", ")}; known: ${Object.keys(SUITES).join(", ")}`);
  process.exit(2);
}
const required = process.env.E2E_REQUIRED === "1";
const suites = asked.length ? asked : Object.keys(SUITES);

/** A suite that cannot run: skipped with why, or failed where it is required. */
function skip(name, why) {
  console.log(`${required ? "FAIL" : "skip"}  ${name}: ${why}`);
  return required ? 1 : 0;
}

// The dense day for the Overview's chart (I27), on its own: no browser needed.
let failed = runDaySelfTest();
const runnable = suites.filter((name) => {
  const why = name === "dashboard" ? dashboardMissing() : null;
  if (why) failed += skip(name, why);
  return !why;
});
if (runnable.length) {
  const { browser, why } = await launch();
  if (!browser) {
    for (const name of runnable) failed += skip(name, why);
  } else {
    const server = await serve();
    try {
      // The checks themselves first: a suite is only as good as what they find.
      failed += await runSelfTest(browser, server.origin);
      for (const name of runnable) failed += await SUITES[name](browser, server.origin);
    } finally {
      await browser.close();
      await server.close();
    }
  }
}
console.log(failed ? `${failed} view(s) or suite(s) with problems` : "no problem found");
process.exit(failed ? 1 : 0);
