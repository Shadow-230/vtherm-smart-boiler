// J4's DB1 (devenv/j4/vt_dashboard.py): the plugin in the real VTherm Dashboard of a test Home
// Assistant, in the headless Chromium the page's browser tests use (frontend/e2e/browser.mjs,
// scripts/bootstrap_browser.sh). It only looks, and judges nothing — the scenario does: each view
// opened at its width and language with the runner's token, it collects what the dashboard
// mounted of the plugin — each contribution, its failure, whether its element drew something, an
// error the element shows, the props the host gave it —, the plugin's definition as the
// dashboard's registry holds it, the console's and the page's errors, and any "could not be shown".
// It reaches only the instance's own address: a request to any other is refused, and said.
//
// Input: the plan as JSON on stdin — {probe} to see only whether Chromium starts, or {plugin,
// views: [{name, path, width, lang, expect}]}; J4_HA_URL and J4_HA_TOKEN in its environment, never
// on its command line. Output: one JSON line on stdout — {browser: false, why} where Chromium does
// not start, else {browser: true, views: [...]}.
//
// Usage (the scenario starts it): scripts/env.sh node devenv/j4/vt_dashboard.mjs < plan.json
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const BROWSER_MODULE = join(here, "../../frontend/e2e/browser.mjs");
/** How long a view may take to show what it should, and how long it is watched after. */
const READY_MS = Number(process.env.J4_DB_READY_MS ?? 45000);
const SETTLE_MS = Number(process.env.J4_DB_SETTLE_MS ?? 2000);
const POLL_MS = 500;
/** The dashboard's text for a contribution it could not mount (its `shell.page.error`), in each of
 * its languages (0.3.1: English, French, German). */
const FAILURE_TEXTS = ["could not be shown", "n'a pas pu être affichée", "konnte nicht angezeigt werden"];
const CLIP = 300;

function say(result) {
  process.stdout.write(`${JSON.stringify(result)}\n`);
}

function firstLine(error) {
  return String(error?.message ?? error).split("\n")[0].slice(0, CLIP);
}

async function readPlan() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  const text = Buffer.concat(chunks).toString("utf8").trim();
  return text ? JSON.parse(text) : {};
}

/** What the page shows of the plugin now; run in the page. */
function collect({ plugin, failureTexts }) {
  const found = {
    location: location.pathname,
    panel: false,
    registered: null,
    definition: null,
    issues: [],
    mounted: [],
    texts: [],
  };
  const scanText = (root) => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      const text = node.textContent ?? "";
      if (failureTexts.some((phrase) => text.includes(phrase))) found.texts.push(text.trim().slice(0, 300));
    }
  };
  /** The element's error banners (`.error[role=alert]`, the curve's `.problem[role=alert]`), through its own shadow roots. */
  const alertsIn = (root) => {
    const out = [];
    const walk = (at) => {
      for (const el of at.querySelectorAll("*")) {
        if (el.matches(".error[role=alert], .problem[role=alert]")) {
          out.push((el.textContent ?? "").trim().replace(/\s+/g, " ").slice(0, 300));
        }
        if (el.shadowRoot) walk(el.shadowRoot);
      }
    };
    walk(root);
    return out;
  };
  const walk = (root) => {
    scanText(root);
    for (const el of root.querySelectorAll("*")) {
      if (el.localName === "vtherm-dashboard-panel") found.panel = true;
      if (el.localName === "vtherm-contribution" && String(el.contributionId ?? "").startsWith(`${plugin}.`)) {
        const element = el.element;
        const own = element?.shadowRoot ?? element;
        const props = el.props ?? {};
        found.mounted.push({
          id: String(el.contributionId),
          tag: String(el.tag ?? ""),
          failure: el.failure === undefined ? null : String(el.failure).slice(0, 300),
          rendered: Boolean(
            element?.isConnected && own && (own.childElementCount > 0 || (own.textContent ?? "").trim() !== ""),
          ),
          alerts: own ? alertsIn(own) : [],
          props: Object.keys(props).sort(),
          language: typeof props.language === "string" ? props.language : null,
        });
      }
      if (el.shadowRoot) walk(el.shadowRoot);
    }
  };
  walk(document);
  const registry = globalThis.VThermUiPluginRegistry;
  if (registry) {
    found.registered = Boolean(registry.isRegistered?.(plugin));
    const definition = (registry.definitions?.() ?? []).find((one) => one?.id === plugin);
    if (definition) {
      found.definition = Object.fromEntries(
        Object.entries(definition.contributions ?? {}).map(([hook, list]) => [
          hook,
          (Array.isArray(list) ? list : []).map((one) => String(one?.id)),
        ]),
      );
    }
    try {
      found.issues = (registry.issues?.() ?? [])
        .map((issue) => JSON.stringify(issue))
        .filter((text) => text.includes(plugin))
        .map((text) => text.slice(0, 300));
    } catch {
      found.issues = [];
    }
  }
  return found;
}

/** Whether a view shows what it should: the dashboard's panel, and each expected contribution
 * mounted — drawn, or failed. */
function ready(found, expect) {
  if (!found.panel) return false;
  return expect.every((id) => found.mounted.some((one) => one.id === id && (one.failure !== null || one.rendered)));
}

/** One view at its width and language, signed in with the token; its facts. */
async function view(browser, origin, token, plugin, spec) {
  const context = await browser.newContext({ viewport: { width: spec.width, height: 900 } });
  const blocked = new Set();
  await context.route("**/*", (route) => {
    const url = route.request().url();
    if (url.startsWith("data:") || url.startsWith("blob:") || new URL(url).origin === origin) return route.continue();
    blocked.add(url.slice(0, CLIP));
    return route.abort();
  });
  // Home Assistant's frontend reads its tokens and the user's language from the browser's storage:
  // a long-lived token never runs out, so nothing asks to renew it.
  const tokens = JSON.stringify({
    access_token: token,
    token_type: "Bearer",
    expires_in: 1800,
    hassUrl: origin,
    clientId: `${origin}/`,
    expires: Date.now() + 10 * 365 * 86400 * 1000,
    refresh_token: "",
  });
  await context.addInitScript(
    ([stored, language]) => {
      window.localStorage.setItem("hassTokens", stored);
      if (language) window.localStorage.setItem("selectedLanguage", JSON.stringify(language));
    },
    [tokens, spec.lang ?? null],
  );
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(`page error: ${firstLine(error)}`));
  page.on("console", (message) => {
    if (message.type() !== "error") return;
    const where = message.location()?.url ?? "";
    if (where && blocked.has(where.slice(0, CLIP))) return; // a refused request: said apart
    errors.push(`console error: ${message.text().slice(0, CLIP)}`);
  });
  const out = { name: spec.name, path: spec.path, width: spec.width, lang: spec.lang ?? null };
  try {
    await page.goto(`${origin}${spec.path}`, { waitUntil: "domcontentloaded", timeout: READY_MS });
    const args = { plugin, failureTexts: FAILURE_TEXTS };
    const expect = Array.isArray(spec.expect) ? spec.expect : [];
    const until = Date.now() + READY_MS;
    let found = await page.evaluate(collect, args);
    while (Date.now() < until && !ready(found, expect)) {
      await page.waitForTimeout(POLL_MS);
      found = await page.evaluate(collect, args);
    }
    out.ready = ready(found, expect);
    await page.waitForTimeout(SETTLE_MS);
    Object.assign(out, await page.evaluate(collect, args));
    out.signed_in = !page.url().includes("/auth/authorize");
  } catch (error) {
    out.problem = `the view did not open: ${firstLine(error)}`;
  }
  out.errors = errors;
  out.blocked = [...blocked];
  await context.close();
  return out;
}

const plan = await readPlan();
let launch;
try {
  ({ launch } = await import(pathToFileURL(BROWSER_MODULE).href));
} catch (error) {
  say({ browser: false, why: `the page's browser tests cannot load (${firstLine(error)}): run npm ci in frontend/` });
  process.exit(0);
}
const { browser, why } = await launch();
if (!browser) {
  say({ browser: false, why });
  process.exit(0);
}
try {
  if (plan.probe) {
    say({ browser: true, views: [] });
  } else if (!URL.canParse(process.env.J4_HA_URL ?? "")) {
    say({ browser: true, views: [], problem: "no instance address in J4_HA_URL" });
  } else {
    const origin = new URL(process.env.J4_HA_URL).origin;
    const token = process.env.J4_HA_TOKEN ?? "";
    const views = [];
    for (const spec of plan.views ?? []) views.push(await view(browser, origin, token, plan.plugin, spec));
    say({ browser: true, views });
  }
} finally {
  await browser.close();
}
