// W31 (docs/en/development/plans/plan-w31-boiler-now.md, W31.6): the installation's drawing tells what
// the plugin knows. On the page's sample, each case set by the preview's switches
// (frontend/preview/index.html): the words the plan's rules R4–R6 give the circuits, the boiler,
// the legend and the status are there, and the words of a case they rule out are not. The page's
// Overview (page.mjs) and Boiler now in the VTherm Dashboard (dashboard.mjs) run the same cases;
// the layout checks (checks.mjs) find text cut or out of its box.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ROOT } from "./server.mjs";

/** The cases: the preview's switches, the words present and the words absent (translation keys of
 * the page). The sample's two circuits both have a room calling. `water` (W35, optional) says what
 * the drawing shows of the water: `flow` the white dashes, `valve` a green port on a valve,
 * `pump` a green pump — `true` where drawn, `false` where not; a key left out is not checked. */
export const NOW_CASES = [
  {
    // Called and burning for heating, the pump on: the preview's default.
    name: "now-burning",
    query: "",
    words: ["schematic.burning_heating", "schematic.takes_heat", "schematic.legend_idle", "schematic.legend_moving", "status.heat_burning"],
    absent: ["schematic.no_heat", "schematic.circulates_not_heated"],
    water: { flow: true, valve: true, pump: true },
  },
  {
    // Called, the burner not lit, the pump on (R4 row 2): the water circulates unheated. A pump
    // signal that says on shows the water moving with the flame out (0.2.5's rule, kept).
    name: "now-called-unlit",
    query: "&flame=0",
    words: ["schematic.called", "schematic.circulates_not_heated", "schematic.legend_moving", "status.heat_called"],
    absent: ["schematic.takes_heat", "status.heat_burning"],
    water: { flow: true, valve: true, pump: true },
  },
  {
    // Hot water (R4 row 1): no circuit takes heat; the tank's loop moves.
    name: "now-hot-water",
    query: "&dhw=1",
    words: ["schematic.burning_hot_water", "schematic.no_heat", "status.heat_burning"],
    absent: ["schematic.takes_heat"],
    water: { flow: true, valve: true, pump: true },
  },
  {
    // No pump signal picked (W35-D1): the burner burns for heating, so the boiler's water is drawn
    // moving — the dashes, the valve's heating port and the boiler's pump green; the circuits
    // take heat as before. The legend has its own text.
    name: "now-pump-not-picked",
    query: "&pump=none",
    words: ["schematic.burning_heating", "schematic.takes_heat", "schematic.legend_moving", "schematic.legend_no_pump"],
    absent: ["schematic.legend_pump_unknown"],
    water: { flow: true, valve: true, pump: true },
  },
  {
    // No pump signal picked, the burner burning for hot water: the tank's loop moves, the circuits
    // take no heat (R4 row 1).
    name: "now-pump-not-picked-hot-water",
    query: "&pump=none&dhw=1",
    words: ["schematic.burning_hot_water", "schematic.no_heat", "schematic.legend_moving", "schematic.legend_no_pump", "status.heat_burning"],
    absent: ["schematic.takes_heat", "schematic.legend_pump_unknown"],
    water: { flow: true, valve: true, pump: true },
  },
  {
    // No pump signal picked, called with the burner not lit: no flame, no water drawn moving; a
    // call alone is never drawn as heating or moving (W35-D1).
    name: "now-pump-not-picked-unlit",
    query: "&pump=none&flame=0",
    words: ["schematic.called", "schematic.no_heat", "schematic.legend_moving", "schematic.legend_no_pump", "status.heat_called"],
    absent: ["schematic.takes_heat", "schematic.circulates_not_heated", "status.heat_burning"],
    water: { flow: false, valve: false, pump: false },
  },
  {
    // A pump signal that says off: nothing drawn moving though the burner burns (W35-D1).
    name: "now-pump-off",
    query: "&pump=off",
    words: ["schematic.burning_heating", "schematic.legend_moving"],
    absent: ["schematic.takes_heat", "schematic.legend_no_pump", "schematic.legend_pump_unknown"],
    water: { flow: false, valve: false, pump: false },
  },
  {
    // The pump signal stale (Signal problems, now): not known (R1, R6); nothing drawn moving,
    // though the burner burns (W35-D1).
    name: "now-pump-stale",
    query: "&stale=pump",
    words: ["schematic.takes_heat", "schematic.legend_pump_unknown"],
    absent: ["schematic.legend_moving", "schematic.legend_no_pump"],
    water: { flow: false, valve: false, pump: false },
  },
  {
    // The hot-water signal not picked, the burner not lit: waiting, the valve's side not known —
    // the burner known unlit, so no circuit takes heat (R4 row 4); no water past the boiler is
    // drawn moving, no valve port green.
    name: "now-hot-water-signal-not-picked-unlit",
    query: "&dhwsignal=none&flame=0",
    words: ["schematic.called", "schematic.no_heat", "status.heat_called"],
    absent: ["schematic.takes_heat", "schematic.circulates_not_heated"],
    water: { flow: false, valve: false },
  },
  {
    // W33.7 (plan-w33-outdoor-cutoff.md, W33-D6): VT calls, the outdoor cut-off holds central heating off
    // (the preview's `cutoff=holding`: Control state idle, `call_reason` outdoor_cutoff, status
    // holding, a threshold and the outdoor value) and the burner is out. The page does not say
    // the boiler is called and waiting, no flame is drawn lit or outlined, no circuit takes
    // heat. The cut-off's own words are checked by the page's unit tests (frontend/src/
    // outdoor-cutoff.test.ts), which know their keys; here only what must be absent.
    name: "now-outdoor-cutoff",
    query: "&flame=0&cutoff=holding",
    words: [],
    absent: [
      "schematic.called",
      "schematic.called_burner_unknown",
      "schematic.burning_heating",
      "schematic.burning_hot_water",
      "schematic.takes_heat",
      "schematic.circulates_not_heated",
      "status.heat_called",
      "status.heat_called_unknown",
      "status.heat_burning",
    ],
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

/** In the page: what the installation's drawing — the `vtherm-smart-boiler-schematic` element —
 * under the first element `selector` shows of the water (W35), through shadow roots: the `d` of the
 * dashes (`path.flow`), of the valves' green ports (`path.valve.on`) and of the green pump marks
 * (`path.pump-mark.on`). Only the drawing is read: the 24-hour chart beside it has a
 * `path.line.flow` of its own. `null` where there is no such element or no drawing under it. It
 * runs in the page: it holds its own helpers. */
export function drawnWater(selector) {
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  const DRAWING = "vtherm-smart-boiler-schematic";
  const found = { flow: [], valve: [], pump: [] };
  const wanted = { flow: "path.flow", valve: "path.valve.on", pump: "path.pump-mark.on" };
  let drawings = 0;
  // Inside a drawing's own shadow root: its paths.
  const read = (node) => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.matches("path.flow")) drawings += 1;
      for (const [key, css] of Object.entries(wanted)) {
        if (node.matches(css)) found[key].push(node.getAttribute("d") ?? "");
      }
      if (node.shadowRoot) read(node.shadowRoot);
    }
    for (const child of node.childNodes) read(child);
  };
  // Anywhere else: look for the drawing's element, and read only that.
  const find = (node) => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.matches(DRAWING)) {
        if (node.shadowRoot) read(node.shadowRoot);
        return;
      }
      if (node.shadowRoot) find(node.shadowRoot);
    }
    for (const child of node.childNodes) find(child);
  };
  find(root);
  if (!drawings) return null;
  return { flow: found.flow.join(""), valve: found.valve.join(""), pump: found.pump.join("") };

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

/** What is wrong with the water the drawing shows (`drawnWater`'s) against a case's `water`. */
export function waterProblems(nowCase, water) {
  if (!nowCase.water) return [];
  if (water == null) return ["the drawing is not on the page, its water cannot be read"];
  const names = { flow: "the white dashes", valve: "a green port on a valve", pump: "a green pump" };
  const problems = [];
  for (const [key, expected] of Object.entries(nowCase.water)) {
    const drawn = water[key] !== "";
    if (drawn && !expected) problems.push(`draws ${names[key]} where this case draws no water moving`);
    if (!drawn && expected) problems.push(`does not draw ${names[key]} where this case draws the water moving`);
  }
  return problems;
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
