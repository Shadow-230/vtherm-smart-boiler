// Every view at the full hours (the owner, 2026-12-07: "verify every screen at the full hour"):
// a time axis's labels sit by its hours, and a label at an hour near either end of the axis left
// its card — the Journal's at 18:00, the Burner tab's "00:00" — found only by a run at that hour.
// Runs `run.mjs` with the page's clock set (E2E_CLOCK, browser.mjs) 30 s after and 30 s before
// each of the 24 hours of one day — each width in English and Polish, each in the profile's 12-
// and 24-hour time format (E2E_ALL_LANGUAGES), so an hour reads "8:00 PM" and "20:00" in both — a
// few at a time, and prints each moment's problems. Exit code 1
// when a moment has one. Its screenshots go to .tmp/screenshots/at-<moment>/.
//
// Usage: node e2e/hours.mjs [suite ...]
//   E2E_HOURS_DAY=2026-12-08, E2E_HOURS_AT_ONCE=4 (runs side by side; a browser each),
//   E2E_HOURS_FROM=0 and E2E_HOURS_TO=23 (the first and last hour: a part of the day).
import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const day = process.env.E2E_HOURS_DAY ?? "2026-12-08";
const atOnce = Number(process.env.E2E_HOURS_AT_ONCE ?? 4);
const first = Number(process.env.E2E_HOURS_FROM ?? 0);
const last = Number(process.env.E2E_HOURS_TO ?? 23);
const suites = process.argv.slice(2);
const moments = [];
for (let hour = first; hour <= last; hour += 1) {
  const hh = String(hour).padStart(2, "0");
  moments.push(`${day}T${hh}:00:30Z`, `${day}T${hh}:59:30Z`);
}

/** One moment's run: its problem lines, or why it did not run. */
function runAt(moment) {
  return new Promise((done) => {
    const child = spawn(process.execPath, [join(here, "run.mjs"), ...suites], {
      env: { ...process.env, E2E_CLOCK: moment, E2E_ALL_LANGUAGES: "1" },
      stdio: ["ignore", "pipe", "pipe"],
    });
    let out = "";
    child.stdout.on("data", (chunk) => (out += chunk));
    child.stderr.on("data", (chunk) => (out += chunk));
    child.on("close", (code) => {
      const lines = out.split("\n").filter((line) => /^(FAIL|skip) |^ {8}- /.test(line));
      done({ moment, code, lines });
    });
  });
}

const results = [];
let next = 0;
async function worker() {
  while (next < moments.length) {
    const moment = moments[next++];
    const result = await runAt(moment);
    results.push(result);
    console.log(`${result.code === 0 ? "ok  " : "FAIL"}  ${moment}`);
    for (const line of result.lines) console.log(`      ${line}`);
  }
}
await Promise.all(Array.from({ length: atOnce }, worker));
const failed = results.filter((r) => r.code !== 0);
console.log(failed.length ? `${failed.length} of ${moments.length} moments with problems` : `all ${moments.length} moments without a problem`);
process.exit(failed.length ? 1 : 0);
