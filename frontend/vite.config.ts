// The builds of the two modules the plugin serves, written beside its code: the Boiler page's
// (docs/en/development/plans/plan-i10-boiler-page.md), and, in the mode "dashboard", the VTherm
// Dashboard's (plan-vd-vtherm-dashboard.md, VD2), which imports the page's at run time and bundles
// none of it. `npm run build` builds both and writes the licenses of the packages bundled into
// either (scripts/build.mjs).
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const here = dirname(fileURLToPath(import.meta.url));
const outDir = resolve(here, "../custom_components/vtherm_smart_boiler/frontend");

/** Each module: its source and the file the plugin serves. */
const MODULES = {
  page: { entry: "src/panel.ts", file: "vtherm-smart-boiler-panel.js" },
  dashboard: { entry: "src/dashboard.ts", file: "vtherm-smart-boiler-dashboard.js" },
} as const;

export default defineConfig(({ mode }) => {
  const module = mode === "dashboard" ? MODULES.dashboard : MODULES.page;
  return {
    build: {
      outDir,
      emptyOutDir: false, // the translations, the other module and the licenses live there too
      target: "es2022",
      minify: true,
      sourcemap: false,
      lib: {
        entry: resolve(here, module.entry),
        formats: ["es"],
        fileName: () => module.file,
      },
    },
    test: {
      include: ["src/**/*.test.ts"],
    },
  };
});
