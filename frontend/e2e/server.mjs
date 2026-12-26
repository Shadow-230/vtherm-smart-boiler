// The browser tests' server (docs/en/development/plans/plan-u-dashboard-ui.md, U6): a small static
// server on 127.0.0.1, on a free port, started and stopped by the tests (run.mjs). It serves what
// Home Assistant would, at Home Assistant's addresses:
//
// - the plugin's built modules and their texts from custom_components/vtherm_smart_boiler/frontend/
//   at the address panel.py gives (`/vtherm_smart_boiler_frontend/…`);
// - the VTherm Dashboard's released frontend, unpacked by scripts/bootstrap_dashboard.sh, at the
//   address the dashboard's own panel.py gives (`/vtherm_dashboard_static/…`);
// - the harness (e2e/harness/) under `/e2e/`, and under `/e2e/fixtures/` the plugin's own
//   commands' answers the harness serves (e2e/fixtures/, tests/integration/test_e2e_fixtures.py);
// - the page on sample data (frontend/preview/index.html) for `/` and every address under
//   `/vtherm`, the dashboard's own path, so its router finds its page; `?dashboard=1` there hands
//   the sample to the dashboard instead of the page (e2e/harness/dashboard-host.js);
// - the dashboard's plugin list as `vtherm_dashboard/get_ui_plugins` answers it, built here from
//   the dashboard's native plugins (its native_plugins.py, read as text) and the plugin's own
//   declaration (dashboard.py, panel.py and const.py, read as text), so it follows both.
//
// The preview imports the page's module at `/vtherm-smart-boiler-panel.js`; here that address is a
// one-line module importing the plugin's served address, the one the dashboard's module imports
// too (`start.ts`), so the browser runs the page's module once, as in Home Assistant.
import { createHash } from "node:crypto";
import { existsSync, readFileSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { dirname, extname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
export const ROOT = resolve(here, "../..");
const PLUGIN = join(ROOT, "custom_components/vtherm_smart_boiler");
export const DASHBOARD_VERSION = "0.5.2";
export const DASHBOARD_DIR = join(ROOT, ".tools/vtherm_dashboard", DASHBOARD_VERSION);

const TYPES = {
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".woff2": "font/woff2",
};

/** A Python constant's string value from a source file, read as text: `NAME = "value"`. */
function constant(file, name) {
  const found = readFileSync(file, "utf8").match(new RegExp(`^${name}\\s*=\\s*f?"([^"]*)"`, "m"));
  if (!found) throw new Error(`${name} not found in ${file}`);
  return found[1];
}

/** What panel.py and dashboard.py give: the static path, the modules, the plugin's declaration. */
export function pluginDeclaration() {
  const domain = constant(join(PLUGIN, "const.py"), "DOMAIN");
  const panel = join(PLUGIN, "panel.py");
  const dashboard = join(PLUGIN, "dashboard.py");
  const staticUrl = constant(panel, "STATIC_URL").replace("{DOMAIN}", domain);
  const pageModule = constant(panel, "PANEL_MODULE");
  const dashboardModule = constant(panel, "DASHBOARD_MODULE");
  const pluginIdSource = readFileSync(dashboard, "utf8").match(/^PLUGIN_ID\s*=\s*(\w+)/m)?.[1];
  const id = pluginIdSource === "DOMAIN" ? domain : JSON.parse(pluginIdSource ?? '""');
  // panel.module_version: the first 12 hex digits of the module's SHA-256.
  const version = (module) =>
    createHash("sha256").update(readFileSync(join(PLUGIN, "frontend", module))).digest("hex").slice(0, 12);
  const page = version(pageModule);
  return {
    id,
    staticUrl,
    pageUrl: `${staticUrl}/${pageModule}?v=${page}`,
    // dashboard.async_module_url
    dashboardUrl: `${staticUrl}/${dashboardModule}?v=${version(dashboardModule)}&panel=${page}`,
    constraint: constant(dashboard, "DASHBOARD_VERSIONS"),
  };
}

/** The dashboard's answer to `vtherm_dashboard/get_ui_plugins`, as its websocket_api.py and
 * plugin_list.py build it: the native plugins in their order (each after the one before, all but
 * `core` requiring `core`), then the plugin, declared with no dependency (`register_ui_plugin`'s
 * defaults), ranked after them as their topological order puts it. */
export function uiPlugins() {
  const source = readFileSync(join(DASHBOARD_DIR, "native_plugins.py"), "utf8");
  const tuple = source.match(/NATIVE_PLUGIN_ORDER[^=]*=\s*\(([\s\S]*?)\)/)?.[1] ?? "";
  const natives = [...tuple.matchAll(/"([a-z_]+)"/g)].map((found) => found[1]);
  if (!natives.length || natives[0] !== "core") throw new Error("the dashboard's native plugins were not found");
  const ours = pluginDeclaration();
  const entry = (id, rest) => ({
    id,
    requires: [],
    load_after: [],
    load_before: [],
    state: "ready",
    reason: null,
    details: {},
    ...rest,
  });
  return {
    dashboard_version: DASHBOARD_VERSION,
    plugins: [
      ...natives.map((id, order) =>
        entry(id, {
          js_url: `/vtherm_dashboard_static/plugins/${id}.js?v=${DASHBOARD_VERSION}`,
          dashboard_version: `==${DASHBOARD_VERSION}`,
          requires: id === "core" ? [] : ["core"],
          load_after: order === 0 ? [] : [natives[order - 1]],
          source: "native",
          order,
        }),
      ),
      entry(ours.id, {
        js_url: ours.dashboardUrl,
        dashboard_version: ours.constraint,
        source: "installed",
        order: natives.length,
      }),
    ],
  };
}

/** The line of the preview (frontend/preview/index.html) after which its sample is complete: the
 * panel is looked up once `installation`, `states` and `hass` stand. */
const SAMPLE_DONE = 'const panel = document.querySelector("vtherm-smart-boiler-panel");';

/** The preview as the tests serve it: the sample as it is, and — only where the address says
 * `?waters=<case>` — the house with water by callers (W32 step 11, harness/waters.js) put into it
 * before the page or the dashboard takes it. The preview holds no case of it. A preview whose
 * line changed fails loudly, never serves the plain sample under that address. */
export function previewPage() {
  const html = readFileSync(join(here, "../preview/index.html"), "utf8");
  if (!html.includes(SAMPLE_DONE)) throw new Error(`the preview no longer holds: ${SAMPLE_DONE}`);
  const house = `${SAMPLE_DONE}
  if (query.get("waters")) (await import("/e2e/waters.js")).apply({ installation, states, query, lang });`;
  return html.replace(SAMPLE_DONE, () => house);
}

/** A file under `base` for the rest of a path; `null` outside it or where there is none. */
function under(base, rest) {
  const file = resolve(base, `.${sep}${decodeURIComponent(rest)}`);
  if (file !== base && !file.startsWith(base + sep)) return null;
  return existsSync(file) && statSync(file).isFile() ? file : null;
}

/** Starts the server; resolves to its origin and a `close()`. */
export function serve() {
  const ours = pluginDeclaration();
  const routes = [
    ["/vtherm_dashboard_static/", join(DASHBOARD_DIR, "www")],
    [`${ours.staticUrl}/`, join(PLUGIN, "frontend")],
    ["/translations/", join(PLUGIN, "translations")],
    ["/e2e/fixtures/", join(here, "fixtures")],
    ["/e2e/", join(here, "harness")],
  ];
  const server = createServer((request, response) => {
    const path = new URL(request.url ?? "/", "http://localhost").pathname;
    const send = (status, type, body) => {
      response.writeHead(status, { "content-type": type, "cache-control": "no-store" });
      response.end(body);
    };
    if (path === "/vtherm-smart-boiler-panel.js") {
      return send(200, TYPES[".js"], `import ${JSON.stringify(ours.pageUrl)};\n`);
    }
    if (path === "/e2e/ui-plugins.json") return send(200, TYPES[".json"], JSON.stringify(uiPlugins()));
    if (path === "/" || path === "/index.html" || path === "/vtherm" || path.startsWith("/vtherm/")) {
      return send(200, TYPES[".html"], previewPage());
    }
    for (const [prefix, base] of routes) {
      if (!path.startsWith(prefix)) continue;
      const file = under(base, path.slice(prefix.length));
      if (!file) break;
      return send(200, TYPES[extname(file)] ?? "application/octet-stream", readFileSync(file));
    }
    return send(404, "text/plain; charset=utf-8", `not found: ${path}`);
  });
  return new Promise((done, failed) => {
    server.once("error", failed);
    server.listen(0, "127.0.0.1", () => {
      const { port } = server.address();
      done({ origin: `http://127.0.0.1:${port}`, close: () => new Promise((closed) => server.close(closed)) });
    });
  });
}
