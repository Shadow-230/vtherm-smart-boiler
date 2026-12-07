// The layout checks tested on purpose-made defects (harness/selftest.html), before T2 and T3 rely
// on them (docs/en/development/plans/plan-dashboard-ui.md, U7: each test fails on the defect it
// guards): each defect found, and nothing else — nothing in the element with none.
import { checkLayout, open, report } from "./browser.mjs";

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

/** Runs the self-test; resolves to 1 where the checks miss a defect or find one that is not. */
export async function runSelfTest(browser, origin) {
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
