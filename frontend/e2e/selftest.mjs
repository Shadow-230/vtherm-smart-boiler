// The layout checks tested on purpose-made defects (harness/selftest.html), before T2 and T3 rely
// on them (docs/en/development/plans/plan-u-dashboard-ui.md, U7: each test fails on the defect it
// guards): each defect found, and nothing else — nothing in the element with none. The chart's
// checks likewise (chart.mjs, I27; harness/chart-selftest.html).
import { checkLayout, open, report } from "./browser.mjs";
import { chartProblems, HOUR_MARKS_MIN, inspectCharts, LEGEND_MIN_PX } from "./chart.mjs";

const WIDTH = 1280;
/** Each defect of the page, as the checks must name it. */
const EXPECTED = [
  /^vtherm-smart-boiler-wide: div "too wide" reaches \d+ px past the side of its card$/,
  /^vtherm-smart-boiler-cut: p "Cut without an ellipsis here" cut on the right by \d+ px, without an ellipsis$/,
  /^vtherm-smart-boiler-broken: the word "Yes" broken across two lines in dd "Yes"$/,
  /^vtherm-smart-boiler-rows: cards side by side of different heights \(100, 160 px\)/,
  /^vtherm-smart-boiler-scroll: div "a wide table" scrolls sideways by \d+ px on a wide screen$/,
  /^vtherm-smart-boiler-bottom: \d+ px of it cut at the bottom of its card$/,
  /^schematic: 6\d\d px tall for 2 circuit\(s\), above its 400 px$/,
  /^schematic: its drawing 320 px tall, above its 300 px$/,
  /^vtherm-smart-boiler-inset: p "Too close to its side" 4 px from the left side of its card, under 16 px$/,
  /^vtherm-smart-boiler-inset: button "Set" 4 px from the right side of its card, under 16 px$/,
  /^vtherm-smart-boiler-placeholder: the raw placeholder \{now\} shown in p "Since \{now\}"$/,
  /^vtherm-smart-boiler-inset-cut: p "Inside a box that cuts" 4 px from the left side of its card, under 16 px$/,
  /^vtherm-smart-boiler-placeholder: the raw placeholder \{query\} shown in input$/,
];

/** The chart's defects (harness/chart-selftest.html), as its checks must name them: each in
 * `vtherm-smart-boiler-chart-bad`, none in `vtherm-smart-boiler-chart-good`. */
const CHART_EXPECTED = [
  /^vtherm-smart-boiler-chart-bad: no hot-water chart \(data-chart="hot-water"\)$/,
  /^vtherm-smart-boiler-chart-bad: no hot-water charge shaded on the water chart \(rect\.charge\)$/,
  /^vtherm-smart-boiler-chart-bad: no legend button for tank$/,
  /^vtherm-smart-boiler-chart-bad: no legend button for tank-setpoint$/,
  /^vtherm-smart-boiler-chart-bad: the legend button setpoint 30 px tall, under 44 px$/,
  /^vtherm-smart-boiler-chart-bad: a click on the legend button flow left aria-pressed "true"$/,
  /^vtherm-smart-boiler-chart-bad: a click on the legend button return did not hide its line$/,
  /^vtherm-smart-boiler-chart-bad: the hour marks "12:00" and "12:30" overlap$/,
  /^vtherm-smart-boiler-chart-bad: the hour mark "21:00" reaches \d+ px past the right side of its card$/,
  /^vtherm-smart-boiler-chart-bad: the hour marks "18:00" and "now" overlap$/,
  /^vtherm-smart-boiler-chart-bad: the moment lines not at one x \(water \d+\.\d, work \d+\.\d\)$/,
  /^vtherm-smart-boiler-chart-bad: the moment's time "12:00" not above the water chart$/,
  /^vtherm-smart-boiler-chart-bad: no lane ch \(data-lane="ch"\)$/,
  /^vtherm-smart-boiler-chart-bad: div\.scroll scrolls sideways by \d+ px$/,
];
/** The good charts read as if no tank were picked: their hot water out of place. */
const WITHOUT_TANK = [
  "vtherm-smart-boiler-chart-good: a hot-water chart without the tank's entities",
  "vtherm-smart-boiler-chart-good: a legend button for tank without the tank's entities",
  "vtherm-smart-boiler-chart-good: a legend button for tank-setpoint without the tank's entities",
];

/** The chart's checks on their purpose-made defects; resolves to 1 where they miss one or find
 * one that is not. */
async function runChartSelfTest(browser, origin) {
  const { page, errors } = await open(browser, WIDTH);
  const problems = [...errors];
  try {
    await page.goto(`${origin}/e2e/chart-selftest.html`);
    await page.waitForFunction(() => window.ready === true);
    const found = await chartProblems(page, { hotWater: true, served: false });
    for (const pattern of CHART_EXPECTED) {
      if (!found.some((problem) => pattern.test(problem))) problems.push(`not found: ${pattern}`);
    }
    for (const problem of found) {
      if (!CHART_EXPECTED.some((pattern) => pattern.test(problem))) problems.push(`found where there is none: ${problem}`);
    }
    // Read as if no tank were picked, the good charts' hot water is out of place, and only that.
    const { problems: without } = await page.evaluate(inspectCharts, {
      what: "layout",
      hotWater: false,
      charges: true,
      hourMarksMin: HOUR_MARKS_MIN,
      legendMinPx: LEGEND_MIN_PX,
      requireMoment: true,
    });
    const good = without.filter((problem) => problem.startsWith("vtherm-smart-boiler-chart-good:"));
    for (const expected of WITHOUT_TANK) if (!good.includes(expected)) problems.push(`not found without the tank: ${expected}`);
    for (const problem of good) if (!WITHOUT_TANK.includes(problem)) problems.push(`found without the tank where there is none: ${problem}`);
  } catch (error) {
    problems.push(`the chart's self-test did not open: ${error.message.split("\n")[0]}`);
  }
  report("the chart's checks on purpose-made defects", problems);
  await page.close();
  return problems.length ? 1 : 0;
}

/** Runs the self-test; resolves to the number of the checks' self-tests — the layout checks', the
 * chart's — that miss a defect or find one that is not. */
export async function runSelfTest(browser, origin) {
  return (await runLayoutSelfTest(browser, origin)) + (await runChartSelfTest(browser, origin));
}

/** The layout checks on their purpose-made defects; resolves to 1 where they miss one or find one
 * that is not. */
async function runLayoutSelfTest(browser, origin) {
  const { page, errors } = await open(browser, WIDTH);
  const problems = [...errors];
  try {
    await page.goto(`${origin}/e2e/selftest.html`);
    await page.waitForFunction(() => window.ready === true);
    const found = await checkLayout(page, WIDTH, { circuits: 2, schematicMax: 400, drawingMax: 300 });
    for (const pattern of EXPECTED) {
      if (!found.some((problem) => pattern.test(problem))) problems.push(`not found: ${pattern}`);
    }
    for (const problem of found) {
      if (!EXPECTED.some((pattern) => pattern.test(problem))) problems.push(`found where there is none: ${problem}`);
    }
  } catch (error) {
    problems.push(`the self-test did not open: ${error.message.split("\n")[0]}`);
  }
  report("the layout checks on purpose-made defects", problems);
  await page.close();
  return problems.length ? 1 : 0;
}
