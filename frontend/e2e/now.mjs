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

/** What sits between two items in deepText's string: one text node, or one `aria-label`, each an
 * item of the page. Not a character any page text holds. */
const ITEM = "␞";

/** In the page: every text under the first element `selector` names, through shadow roots, with
 * the `aria-label`s (the Overview's flame says its state only there), spaces folded, each item
 * (a text node, an `aria-label`) set off by the character ITEM — so a word can be matched as a
 * whole item, never as a piece of a longer one (wordProblems). It runs in the page: it holds its
 * own copy of the character. */
export function deepText(selector) {
  const item = "␞";
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  const parts = [];
  const walk = (node) => {
    if (node.nodeType === Node.TEXT_NODE) parts.push(node.textContent);
    if (node.nodeType === Node.ELEMENT_NODE) {
      const label = node.getAttribute("aria-label");
      if (label) parts.push(label);
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    for (const child of node.childNodes) walk(child);
  };
  walk(root);
  return parts
    .map((part) => part.replace(/\s+/g, " ").trim())
    .filter(Boolean)
    .join(item);

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

const fold = (words) => words.replace(/\s+/g, " ").trim();

/** The circuits' own words (R4): one of them is each circuit's whole item — the card's list item,
 * Boiler now's pill — and several sit inside another ("takes heat" inside "no room the plugin
 * sees takes heat" and inside "circulates, no room the plugin sees takes heat"; in Polish
 * "bierze ciepło" inside the text of `heat_unknown`). */
export const CIRCUIT_WORDS = [
  "schematic.takes_heat",
  "schematic.no_heat",
  "schematic.circulates_not_heated",
  "schematic.circulates_no_room",
  "schematic.no_room_takes_heat",
  "schematic.rooms_unknown",
  "schematic.heat_unknown",
];

/** The page texts of a language the words of a case can sit inside: the drawing's and the
 * status's. */
function pageTexts(lang) {
  pageText(lang, "schematic.takes_heat"); // loads the language
  return ["schematic", "status"].flatMap((group) =>
    Object.entries(texts[lang][group] ?? {})
      .filter(([, value]) => typeof value === "string")
      .map(([name, value]) => [`${group}.${name}`, fold(value)]),
  );
}

/** A word is matched as a whole item where it is a circuit's word or sits inside another page text
 * (in this language); only a text that cannot be inside another is looked for as a piece. */
export function needsWholeItem(lang, key) {
  if (CIRCUIT_WORDS.includes(key)) return true;
  const own = fold(pageText(lang, key));
  return pageTexts(lang).some(([other, text]) => other !== key && text !== own && text.includes(own));
}

/** What is wrong with the words of a case in `text` (deepText's), in a language. */
export function wordProblems(nowCase, text, lang) {
  if (text == null) return ["the part to read is not on the page"];
  const items = text.split(ITEM).map(fold).filter(Boolean);
  const joined = items.join(" ");
  const seen = (key) => {
    const words = fold(pageText(lang, key));
    return needsWholeItem(lang, key) ? items.includes(words) : joined.includes(words);
  };
  const problems = [
    ...nowCase.words
      .filter((key) => !seen(key))
      .map((key) => `missing: “${pageText(lang, key)}” (${key})`),
    ...nowCase.absent
      .filter((key) => seen(key))
      .map((key) => `says what this case rules out: “${pageText(lang, key)}” (${key})`),
  ];
  // A circuit says only the words a case gives: any other of the circuits' words, as an item of its
  // own, is a circuit that regressed, whatever the case's list of absent words holds.
  const given = nowCase.words.filter((key) => CIRCUIT_WORDS.includes(key));
  if (given.length) {
    for (const key of CIRCUIT_WORDS.filter((k) => !given.includes(k) && !nowCase.absent.includes(k))) {
      if (items.includes(fold(pageText(lang, key)))) {
        problems.push(`a circuit says what this case does not give: “${pageText(lang, key)}” (${key})`);
      }
    }
  }
  return problems;
}
