// `npm run build`: the two modules the plugin serves, one after the other (vite.config.ts) — the
// Boiler page's, then the VTherm Dashboard's (docs/en/development/plans/plan-vd-vtherm-dashboard.md,
// VD2) —, then THIRD_PARTY_LICENSES.txt beside them: each npm package bundled into either, with
// its license and, where it has one, its NOTICE (Apache-2.0, 4(d)).
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "vite";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const outDir = resolve(root, "../custom_components/vtherm_smart_boiler/frontend");
const LICENSE_FILES = ["LICENSE", "LICENSE.md", "LICENSE.txt", "license"];
const NOTICE_FILES = ["NOTICE", "NOTICE.md", "NOTICE.txt"];

const outputs = [];
for (const mode of ["production", "dashboard"]) {
  const result = await build({ root, mode, configFile: join(root, "vite.config.ts") });
  for (const output of Array.isArray(result) ? result : [result]) outputs.push(...output.output);
}

/** Each npm package bundled into a module, by name, with its folder. */
const marker = `${sep}node_modules${sep}`;
const packages = new Map();
for (const chunk of outputs) {
  if (chunk.type !== "chunk") continue;
  for (const id of Object.keys(chunk.modules)) {
    const at = id.lastIndexOf(marker);
    if (at < 0) continue;
    const parts = id.slice(at + marker.length).split(sep);
    const name = parts[0].startsWith("@") ? `${parts[0]}/${parts[1]}` : parts[0];
    packages.set(name, id.slice(0, at + marker.length) + name.split("/").join(sep));
  }
}

const read = (dir, names) => {
  const file = names.map((name) => join(dir, name)).find((path) => existsSync(path));
  return file ? readFileSync(file, "utf8").trim() : null;
};
const sections = [...packages.keys()].sort().map((name) => {
  const dir = packages.get(name);
  const meta = JSON.parse(readFileSync(join(dir, "package.json"), "utf8"));
  const license = read(dir, LICENSE_FILES) ?? `License: ${meta.license}`;
  const notice = read(dir, NOTICE_FILES);
  const text = notice ? `${license}\n\nNOTICE\n\n${notice}` : license;
  return `${name} ${meta.version} (${meta.license})\n\n${text}\n`;
});
writeFileSync(
  join(outDir, "THIRD_PARTY_LICENSES.txt"),
  `The Boiler page and its VTherm Dashboard module bundle these packages.\n\n${sections.join(`\n${"-".repeat(72)}\n\n`)}`,
);
