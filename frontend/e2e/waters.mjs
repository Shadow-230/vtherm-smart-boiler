// W32 step 11 (docs/en/development/plans/plan-w32-water-by-callers.md, R8): the house with water by
// callers (harness/waters.js, `?waters=<case>`) as the page's Overview and Boiler now in the VTherm
// Dashboard show it, and the room card in it. The cases and their words, like now.mjs's (W31):
// what the page must say, read from the page's own texts (`pageText`), through shadow roots. The
// layout checks (checks.mjs) are run beside these by the callers (page.mjs, dashboard.mjs).
import { NAMES, ROOMS, WATER_CASES } from "./harness/waters.js";
import { pageText } from "./now.mjs";

/** The house's cases the Overview and Boiler now run, each `{ name, query, case }`: every case of
 * `WATER_CASES` once, and the calling one again in the dark theme. */
export const WATER_VIEWS = [
  ...Object.keys(WATER_CASES).map((name) => ({ name: `waters-${name}`, query: `&waters=${name}`, case: name })),
  { name: "waters-calling-dark", query: "&waters=calling&dark=1", case: "calling" },
];

/** The cases whose room card the dashboard runs, with the `zone` answers of
 * tests/integration/test_e2e_fixtures_waters.py (frontend/e2e/fixtures/zone-waters_*): calling,
 * held, and the one in which VT gives no data for the bedroom. */
export const WATER_ROOM_CASES = ["calling", "held", "silent"];

/** The house's number of circuits: the layout checks' `circuits`. */
export const WATER_CIRCUITS = Object.keys(NAMES).length;

const fold = (words) => words.replace(/\s+/g, " ").trim();

/** In the page: every mark of "the boiler's water is set or held for it" (`.water-now`) under the
 * first element `selector` names, through shadow roots, as `{ kind, name, basis, text, shown }`:
 * `kind` the drawing's own label, Boiler now's circuit list (`widget`) or the card's list of
 * circuits (`list`); `name` the circuit's name beside it; `shown` whether the mark has a box on
 * the screen (the drawing's labels and the list take turns by the card's width). `null` where the
 * element is not on the page. It runs in the page: it holds its own helpers. */
export function waterMarks(selector) {
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  const marks = [];
  const walk = (node) => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.matches(".water-now")) {
        const drawing = node.closest(".named");
        const widget = node.closest("li.circuit");
        const list = node.closest("li");
        const beside = drawing?.querySelector(".name") ?? widget?.querySelector("strong") ?? list?.querySelector(".strong");
        const box = node.getBoundingClientRect();
        marks.push({
          kind: drawing ? "drawing" : widget ? "widget" : "list",
          name: (beside?.textContent ?? "").replace(/\s+/g, " ").trim(),
          basis: node.getAttribute("data-water-now"),
          text: node.textContent.replace(/\s+/g, " ").trim(),
          shown: box.width > 0 && box.height > 0,
        });
      }
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    for (const child of node.childNodes) walk(child);
  };
  walk(root);
  return marks;

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

/** In the page: Boiler now's circuits (`li.circuit[data-circuit]`) under the first element
 * `selector` names, each as `{ id, setting, floor }`: the lines saying what water the circuit
 * follows (`.setting`) and that of its floor rooms (`[data-floor-setting]`). `null` where the
 * element is not on the page. It runs in the page: it holds its own helpers. */
export function circuitLines(selector) {
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  const lines = [];
  const walk = (node) => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.matches("li.circuit[data-circuit]")) {
        const text = (el) => el.textContent.replace(/\s+/g, " ").trim();
        lines.push({
          id: node.getAttribute("data-circuit"),
          setting: [...node.querySelectorAll(".setting:not([data-floor-setting])")].map(text),
          floor: [...node.querySelectorAll("[data-floor-setting]")].map(text),
        });
      }
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    for (const child of node.childNodes) walk(child);
  };
  walk(root);
  return lines;

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

/** In the page: the sentence saying whose water the boiler gives (`[data-water-source]`) under the
 * first element `selector` names, through shadow roots; `null` where there is none. It runs in the
 * page: it holds its own helpers. */
export function waterSentence(selector) {
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  let found = null;
  const walk = (node) => {
    if (found !== null) return;
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.hasAttribute("data-water-source")) {
        found = node.textContent.replace(/\s+/g, " ").trim();
        return;
      }
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    for (const child of node.childNodes) walk(child);
  };
  walk(root);
  return found;

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

/** In the page: the room card's lines (`[data-line]`) under the first element `selector` names,
 * through shadow roots, as `{ name, parts }` — the line's key and the texts of its value (a line of
 * several waters holds one part each). `null` where the element is not on the page. It runs in the
 * page: it holds its own helpers. */
export function roomLines(selector) {
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  const lines = [];
  const walk = (node) => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.hasAttribute("data-line")) {
        const value = node.querySelector("dd");
        const parts = [...(value?.querySelectorAll(".part") ?? [])].map((part) => part.textContent.replace(/\s+/g, " ").trim());
        lines.push({
          name: node.getAttribute("data-line"),
          parts: parts.length ? parts : [(value?.textContent ?? "").replace(/\s+/g, " ").trim()],
        });
      }
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    for (const child of node.childNodes) walk(child);
  };
  walk(root);
  return lines;

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

/** In the page: what is wrong with the rows of the heating curve's settings where each circuit with
 * water of its own tells its curve (`dt[data-circuit]` and its `dd`), under the first element
 * `selector` names, through shadow roots: a circuit's name is shown whole and does not run into the
 * words beside it (its text cut or over its value's box). The long words of a circuit's water
 * ("slope 0.80 · shift 0.5 °C · up to 60 °C") on a phone are what push the name out. `null` where
 * the element is not on the page. It runs in the page: it holds its own helpers. */
export function curveRowProblems(selector) {
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  const rows = [];
  const walk = (node) => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.matches("dt[data-circuit]")) rows.push(node);
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    for (const child of node.childNodes) walk(child);
  };
  walk(root);
  const problems = [];
  for (const term of rows) {
    const name = term.textContent.replace(/\s+/g, " ").trim();
    const value = term.nextElementSibling;
    const words = document.createRange();
    words.selectNodeContents(term);
    const said = words.getBoundingClientRect();
    const box = term.getBoundingClientRect();
    if (term.scrollWidth > term.clientWidth + 1 || said.right > box.right + 1) {
      problems.push(`the circuit “${name}” in the curve's settings runs out of its box (${Math.round(said.width)} px of ${Math.round(box.width)})`);
    }
    if (value) {
      const v = value.getBoundingClientRect();
      const across = said.left < v.right - 1 && said.right > v.left + 1 && said.top < v.bottom - 1 && said.bottom > v.top + 1;
      if (across) problems.push(`the circuit “${name}” in the curve's settings runs into its value “${value.textContent.replace(/\s+/g, " ").trim()}”`);
    }
  }
  return problems;

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

/** The house's circuit, named in a language, as the page shows it. */
const nameOf = (id, lang) => NAMES[id][lang === "pl" ? 0 : 1];

/** What is wrong with the marks of a case (`waterMarks`') against `WATER_CASES[name].marks`, in a
 * language: each expected circuit is marked, in the one basis the case says — calling and held in
 * different words, whole in the list, short in the drawing —, once in each place the card shows it
 * and never twice in one, and no other circuit is; where nobody's water is set, none. The marks
 * the narrow card hides (a box of no size) are not asked for. */
export function waterMarkProblems(name, marks, lang) {
  const found = WATER_CASES[name];
  if (marks == null) return ["the part to read is not on the page, its water marks cannot be read"];
  const problems = [];
  const shown = marks.filter((mark) => mark.shown);
  const expected = new Map(found.marks.map(([id, of]) => [nameOf(id, lang), of]));
  for (const mark of shown) {
    if (!expected.has(mark.name)) {
      problems.push(`marks “${mark.name}” (${mark.kind}) where the water is not set or held for it: “${mark.text}”`);
    }
  }
  for (const [circuit, of] of expected) {
    const own = shown.filter((mark) => mark.name === circuit);
    if (!own.length) problems.push(`does not mark “${circuit}”, whose water is ${found.basis}`);
    for (const kind of new Set(own.map((mark) => mark.kind))) {
      const count = own.filter((mark) => mark.kind === kind).length;
      if (count > 1) problems.push(`marks “${circuit}” ${count} times in its ${kind}`);
    }
    for (const mark of own) {
      const key = `${found.basis}${of === "floor" ? "_floor" : ""}`;
      const words = fold(pageText(lang, `water_source.${mark.kind === "drawing" ? "brief" : "set"}_${key}`));
      if (mark.basis !== found.basis) problems.push(`“${circuit}” (${mark.kind}) is marked ${mark.basis}, the case says ${found.basis}`);
      if (mark.text !== words) problems.push(`“${circuit}” (${mark.kind}) says “${mark.text}”, not “${words}”`);
    }
  }
  return problems;
}

/** The text of a page key up to its first value ("{slope}"), folded: what a setting's line begins
 * with whatever its numbers. */
const beginning = (lang, key) => fold(pageText(lang, key)).split("{")[0].trim();

/** What is wrong with the circuits' lines of water (`circuitLines`') in a language: the house's
 * radiators and ground floor follow the main curve, the hall and the second circuit a curve of
 * their own — never called the main curve —, and the ground floor's floor rooms a fixed water of
 * their own, told on a line of theirs; no other circuit has such a line. */
export function circuitLineProblems(lines, lang) {
  if (lines == null) return ["the circuits' list is not on the page, the circuits' water lines cannot be read"];
  const main = beginning(lang, "mixing.main_curve");
  const own = beginning(lang, "mixing.own_curve");
  const fixed = beginning(lang, "mixing.own_fixed");
  const floor = beginning(lang, "water_source.floor_setting");
  const wanted = {
    radiators: { setting: main, floor: null },
    hall: { setting: own, floor: null },
    ground: { setting: main, floor },
    second: { setting: own, floor: null },
  };
  const problems = [];
  for (const [id, expected] of Object.entries(wanted)) {
    const circuit = lines.find((line) => line.id === id);
    if (!circuit) {
      problems.push(`the circuit ${id} is not in the list`);
      continue;
    }
    const label = nameOf(id, lang);
    if (circuit.setting.length !== 1) problems.push(`“${label}” has ${circuit.setting.length} lines of its water, not one`);
    else if (!circuit.setting[0].startsWith(expected.setting)) {
      problems.push(`“${label}” says “${circuit.setting[0]}” of its water, not “${expected.setting} …”`);
    }
    if (expected.floor == null) {
      if (circuit.floor.length) problems.push(`“${label}” has a line of floor rooms' water: “${circuit.floor[0]}”`);
    } else if (circuit.floor.length !== 1) {
      problems.push(`“${label}” has ${circuit.floor.length} lines of its floor rooms' water, not one`);
    } else if (!circuit.floor[0].startsWith(expected.floor) || !circuit.floor[0].includes(fixed)) {
      problems.push(`“${label}” says “${circuit.floor[0]}” of its floor rooms, not “${expected.floor} ${fixed} …”`);
    }
  }
  // Water of its own is never called the main curve's.
  for (const id of ["hall", "second"]) {
    const circuit = lines.find((line) => line.id === id);
    if (circuit?.setting.some((line) => line.startsWith(main))) {
      problems.push(`“${nameOf(id, lang)}” has water of its own, and is told on the main curve`);
    }
  }
  return problems;
}

/** What is wrong with the sentence of whose water the boiler gives (`waterSentence`'s) against a
 * case: the plugin's own words for calling, held or nobody, with the circuits and the rooms as the
 * page names them, and the rooms VT gives nothing for. */
export function waterSentenceProblems(name, sentence, lang) {
  const found = WATER_CASES[name];
  if (sentence == null) return ["the sentence of whose water the boiler gives is not on the page"];
  const circuit = (id) => {
    if (id === "main") return fold(pageText(lang, "water_source.main"));
    if (id.endsWith(":floor")) {
      return fold(pageText(lang, "water_source.floor")).replace("{name}", nameOf(id.slice(0, -":floor".length), lang));
    }
    return nameOf(id, lang);
  };
  const rooms = (ids) => [...new Set(ids.map((id) => ROOMS[id]))].join(", ");
  const key = found.basis === "nobody" ? "nobody" : found.basis === "held" ? "held" : "calling";
  let words = fold(pageText(lang, `water_source.${key}`))
    .replace("{groups}", found.groups.map(circuit).join(", "))
    .replace("{rooms}", rooms(found.rooms));
  if (found.unknown.length) {
    words += ` ${fold(pageText(lang, "water_source.unknown_rooms")).replace("{rooms}", rooms(found.unknown))}`;
  }
  return sentence === words ? [] : [`says “${sentence}” of whose water the boiler gives, not “${words}”`];
}

/** The room card in the house, by thermostat and case: the lines it must hold, each `[key, text
 * key]` — the water of its own circuits, the boiler's water now, and the data VT gives nothing
 * for. The living room is on the hall's curve of its own, the bedroom on the main curve. In the
 * case where VT gives no data for the bedroom, the bedroom's card says so, and the living room's
 * does not. */
export function roomExpected(thermostat, name) {
  const living = thermostat === "vt_living_room";
  const basis = WATER_CASES[name].basis;
  const water = living ? "dashboard.widget.room.water_own_curve" : "dashboard.widget.room.water_main_curve";
  // The hall's water is the boiler's now (calling, or held); the bedroom's is another's.
  const boiler = living ? `dashboard.widget.room.boiler_water_${basis}` : "dashboard.widget.room.boiler_water_other";
  return {
    water,
    boiler,
    noData: !living && name === "silent",
  };
}

/** What is wrong with the room card's lines (`roomLines`') in a language, against `roomExpected`:
 * the water line, the boiler's water line, and the line of data VT gives none of — only where it
 * applies. */
export function roomLineProblems(thermostat, name, lines, lang) {
  if (lines == null) return ["the room card is not on the page"];
  const expected = roomExpected(thermostat, name);
  const problems = [];
  const said = (line) => lines.find((found) => found.name === line);
  const checks = [
    ["water", expected.water],
    ["boiler_water", expected.boiler],
    ...(expected.noData ? [["vt_data", "dashboard.widget.room.vt_data_none"]] : []),
  ];
  for (const [line, key] of checks) {
    const found = said(line);
    const words = fold(pageText(lang, key));
    if (!found) problems.push(`the room card has no line “${line}” (expected “${words}”)`);
    else if (found.parts.length !== 1 || found.parts[0] !== words) {
      problems.push(`the room card's line “${line}” says “${found.parts.join(" | ")}”, not “${words}”`);
    }
  }
  if (!expected.noData && said("vt_data")) problems.push("the room card says VT gives no data for a room it gives data for");
  return problems;
}
