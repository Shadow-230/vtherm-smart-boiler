// What both browser tests share (docs/en/development/plans/plan-dashboard-ui.md, T2 and T3): the
// headless Chromium scripts/bootstrap_browser.sh puts into .tools/, a view opened at a width with
// its errors collected, the page grown to its whole content, the layout checks, a screenshot.
import { existsSync, mkdirSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright";
import { CARD_INSET_PX, layoutProblems, SIDEWAYS_SCROLL_BELOW_PX } from "./checks.mjs";
import { ROOT } from "./server.mjs";

const LIBS = join(ROOT, ".tools/chromium-libs/usr/lib/x86_64-linux-gnu");

/** The browser, or `null` with why where it cannot start. */
export async function launch() {
  const env = existsSync(LIBS)
    ? { ...process.env, LD_LIBRARY_PATH: [LIBS, process.env.LD_LIBRARY_PATH].filter(Boolean).join(":") }
    : process.env;
  try {
    return { browser: await chromium.launch({ env }) };
  } catch (error) {
    return { why: `Chromium does not start (${String(error.message).split("\n")[0]}); run scripts/bootstrap_browser.sh` };
  }
}

/** A page at `width`, its errors gathered: what the page throws and what it logs as an error. */
export async function open(browser, width) {
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(`page error: ${error.message}`));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(`console error: ${message.text()}`);
  });
  return { page, errors };
}

/** The viewport grown to the whole content — a page that scrolls itself, or one that scrolls in a
 * box of its own, as the dashboard's panel does — so a screenshot shows all of it. */
export async function fit(page, width) {
  for (let i = 0; i < 4; i += 1) {
    const needed = await page.evaluate(() => {
      let extra = 0;
      const walk = (root) => {
        for (const el of root.querySelectorAll("*")) {
          const s = getComputedStyle(el);
          if ((s.overflowY === "auto" || s.overflowY === "scroll") && el.scrollHeight > el.clientHeight + 1) {
            extra = Math.max(extra, el.scrollHeight - el.clientHeight);
          }
          if (el.shadowRoot) walk(el.shadowRoot);
        }
      };
      walk(document);
      return Math.max(document.documentElement.scrollHeight, window.innerHeight + extra);
    });
    if (needed <= page.viewportSize().height) return;
    await page.setViewportSize({ width, height: Math.min(Math.ceil(needed), 12000) });
    await page.waitForTimeout(250);
  }
}

/** The layout checks (checks.mjs) at this width; `schematicMax` and `drawingMax` the bounds of the
 * schematic shown and of its drawing. */
export function checkLayout(page, width, { circuits = 0, schematicMax = 0, drawingMax = 0 } = {}) {
  return page.evaluate(layoutProblems, {
    circuits,
    schematicMax,
    drawingMax,
    inset: CARD_INSET_PX,
    sidewaysScroll: width < SIDEWAYS_SCROLL_BELOW_PX,
  });
}

/** The screenshot of the whole view, into `.tmp/screenshots/<folder>/<name>.png`. */
export async function screenshot(page, folder, name) {
  const dir = join(ROOT, ".tmp/screenshots", folder);
  mkdirSync(dir, { recursive: true });
  const path = join(dir, `${name}.png`);
  await page.screenshot({ path, fullPage: true });
  return path;
}

/** The two widths, each in its language: the desktop in English, the phone in Polish, whose
 * longer words test the layout harder. */
export const WIDTHS = [
  { width: 1280, lang: "en" },
  { width: 390, lang: "pl" },
];

/** A view's outcome on the console: "ok", or "FAIL" with each problem; its screenshot. */
export function report(label, problems, shot) {
  if (!problems.length) {
    console.log(`ok    ${label}${shot ? `  (${shot.replace(/.*\.tmp\//, ".tmp/")})` : ""}`);
    return;
  }
  console.log(`FAIL  ${label}${shot ? `  (${shot.replace(/.*\.tmp\//, ".tmp/")})` : ""}`);
  for (const problem of problems) console.log(`        - ${problem}`);
}
