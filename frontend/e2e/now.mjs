// W31 (docs/en/development/plans/plan-0.2.5-w31.md, W31.6): the installation's drawing tells what
// the plugin knows. On the page's sample, each case set by the preview's switches
// (frontend/preview/index.html): the words the plan's rules R4–R6 give the circuits, the boiler,
// the legend and the status are there, and the words of a case they rule out are not. The page's
// Overview (page.mjs) and Boiler now in the VTherm Dashboard (dashboard.mjs) run the same cases;
// the layout checks (checks.mjs) find text cut or out of its box.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ROOT } from "./server.mjs";

/** The cases: the preview's switches, the words present and the words absent (translation keys of
 * the page). The sample's two circuits both have a room calling. */
export const NOW_CASES = [
  {
    // Called and burning for heating, the pump on: the preview's default.
    name: "now-burning",
    query: "",
    words: ["schematic.burning_heating", "schematic.takes_heat", "schematic.legend_idle", "schematic.legend_moving", "status.heat_burning"],
    absent: ["schematic.no_heat", "schematic.circulates_not_heated"],
  },
  {
    // Called, the burner not lit, the pump on (R4 row 2): the water circulates unheated.
    name: "now-called-unlit",
    query: "&flame=0",
    words: ["schematic.called", "schematic.circulates_not_heated", "schematic.legend_moving", "status.heat_called"],
    absent: ["schematic.takes_heat", "status.heat_burning"],
  },
  {
    // Hot water (R4 row 1): no circuit takes heat.
    name: "now-hot-water",
    query: "&dhw=1",
    words: ["schematic.burning_hot_water", "schematic.no_heat", "status.heat_burning"],
    absent: ["schematic.takes_heat"],
  },
  {
    // No pump signal picked (R6): nothing drawn moving, the legend says where to pick one.
    name: "now-pump-not-picked",
    query: "&pump=none",
    words: ["schematic.burning_heating", "schematic.takes_heat", "schematic.legend_no_pump"],
    absent: ["schematic.legend_moving", "schematic.legend_pump_unknown"],
  },
  {
    // The pump signal stale (Signal problems, now): not known (R1, R6).
    name: "now-pump-stale",
    query: "&stale=pump",
    words: ["schematic.takes_heat", "schematic.legend_pump_unknown"],
    absent: ["schematic.legend_moving", "schematic.legend_no_pump"],
  },
  {
    // The hot-water signal not picked, the burner not lit: waiting, the valve's side not known —
    // the burner known unlit, so no circuit takes heat (R4 row 4).
    name: "now-hot-water-signal-not-picked-unlit",
    query: "&dhwsignal=none&flame=0",
    words: ["schematic.called", "schematic.no_heat", "status.heat_called"],
    absent: ["schematic.takes_heat", "schematic.circulates_not_heated"],
  },
  {
    // Rooms not known (no Calling for heat, R3): every circuit's rooms not seen (R4 row 12).
    name: "now-rooms-unknown",
    query: "&rooms=0",
    words: ["schematic.burning_heating", "schematic.rooms_unknown"],
    absent: ["schematic.takes_heat", "schematic.no_heat"],
  },
];

const texts = {};

/** A page text by its key ("schematic.called"), in a language. */
export function pageText(lang, key) {
  texts[lang] ??= JSON.parse(
    readFileSync(join(ROOT, "custom_components/vtherm_smart_boiler/frontend/translations", `${lang}.json`), "utf8"),
  );
  const text = key.split(".").reduce((node, part) => node?.[part], texts[lang]);
  if (typeof text !== "string") throw new Error(`no page text ${key} in ${lang}.json`);
  return text;
}

/** In the page: every text under the first element `selector` names, through shadow roots, with
 * the `aria-label`s (the Overview's flame says its state only there), spaces folded. */
export function deepText(selector) {
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  const parts = [];
  const walk = (node) => {
    if (node.nodeType === Node.TEXT_NODE) parts.push(node.textContent);
    if (node.nodeType === Node.ELEMENT_NODE) {
      const label = node.getAttribute("aria-label");
      if (label) parts.push(` ${label} `);
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    for (const child of node.childNodes) walk(child);
  };
  walk(root);
  return parts.join(" ").replace(/\s+/g, " ");

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

/** What is wrong with the words of a case in `text` (deepText's), in a language. */
export function wordProblems(nowCase, text, lang) {
  if (text == null) return ["the part to read is not on the page"];
  const fold = (words) => words.replace(/\s+/g, " ");
  return [
    ...nowCase.words
      .filter((key) => !text.includes(fold(pageText(lang, key))))
      .map((key) => `missing: “${pageText(lang, key)}” (${key})`),
    ...nowCase.absent
      .filter((key) => text.includes(fold(pageText(lang, key))))
      .map((key) => `says what this case rules out: “${pageText(lang, key)}” (${key})`),
  ];
}
