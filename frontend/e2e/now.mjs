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
 * `pump` a green pump — `true` where drawn, `false` where not; a key left out is not checked.
 * W45 adds to `water`: `boilerPump` (the boiler's own pump's mark green), `threeWay` (a port of the
 * three-way valve green) and `reach`, where the headers' dashes end: `"none"` (no dashes on the
 * heating side), `"first"` (at the first circuit, the only one the water moves into, short of the
 * installation's last), `"all"` (at the installation's last circuit). And to the case itself:
 * `reasons` (W45, codes of the Heat call's `call_reason` whose texts, from the plugin's own
 * translations, must be said) and `reasonsAbsent` (the ones that must not). W46 adds
 * `statusReasons` and `statusReasonsAbsent`: codes of Control state's `reasons` whose texts, from
 * the plugin's translations, the Overview's status must say, and must not (`statusReasonProblems`;
 * Boiler now in the VTherm Dashboard shows no reasons, so only the Overview is asked).
 * `widgetWords`: words only Boiler now in the VTherm Dashboard must say. */
export const NOW_CASES = [
  {
    // Called and burning for heating, the pump on: the preview's default.
    name: "now-burning",
    query: "",
    words: ["schematic.burning_heating", "schematic.takes_heat", "schematic.legend_idle", "schematic.legend_moving", "status.heat_burning"],
    absent: ["schematic.no_heat", "schematic.circulates_not_heated", "schematic.burning_no_call", "schematic.idle_pump"],
    water: { flow: true, valve: true, pump: true, boilerPump: true, threeWay: true, reach: "all" },
  },
  {
    // W45, row 2 (plan-w45-boiler-now-no-call.md): the rooms have stopped calling and the flame is
    // still lit — `calling=none`: Calling for heat 0, both lists empty, VT's helper off. Every
    // circuit is known closed: no dashes from the boiler on, no port of the three-way valve green,
    // the pump's mark green, and the boiler says "burning · no room calls".
    name: "now-no-call",
    query: "&calling=none",
    words: ["schematic.burning_no_call", "status.heat_burning"],
    absent: ["schematic.burning_heating", "schematic.idle_pump", "schematic.takes_heat", "schematic.called"],
    water: { flow: false, valve: false, boilerPump: true, threeWay: false, reach: "none" },
    // W46 (plan-w46-vt-off-hold-reason.md): the preview's Control state says the hold of VT's "off"
    // — `vt_off_held`, not `demand` — and the Overview's status shows the plugin's text for it.
    statusReasons: ["vt_off_held"],
    statusReasonsAbsent: ["demand"],
  },
  {
    // Row 3: the same water with VT's helper on — a room the plugin does not see might call — and
    // the plain words.
    name: "now-no-call-vt-on",
    query: "&calling=none&vt=on",
    words: ["schematic.burning_heating", "status.heat_burning"],
    absent: ["schematic.burning_no_call", "schematic.idle_pump"],
    water: { flow: false, valve: false, boilerPump: true, threeWay: false, reach: "none" },
  },
  {
    // Row 4: one room, on the radiators, is not known (`unknown=1`): no circuit is known closed, so
    // the headers move to the installation's last circuit, as before; the plain words.
    name: "now-no-call-room-unknown",
    query: "&calling=none&unknown=1",
    words: ["schematic.burning_heating", "status.heat_burning"],
    absent: ["schematic.burning_no_call", "schematic.idle_pump"],
    water: { flow: true, valve: true, boilerPump: true, threeWay: true, reach: "all" },
  },
  {
    // Row 1: only the bedroom calls (`calling=first`): the water moves into the first circuit, the
    // radiators, and the headers' dashes stop there; the second circuit stays still.
    name: "now-first-circuit",
    query: "&calling=first",
    words: ["schematic.burning_heating", "schematic.takes_heat", "schematic.circulates_no_room", "status.heat_burning"],
    absent: ["schematic.burning_no_call", "schematic.idle_pump"],
    water: { flow: true, valve: true, boilerPump: true, threeWay: true, reach: "first" },
  },
  {
    // Row 11: the flame is out, the boiler not called, the pump runs, no room calls: nothing
    // moves, the pump's mark is green, "idle · the pump runs", the status line as before.
    name: "now-idle-pump",
    query: "&flame=0&calling=none&reason=no_demand",
    words: ["schematic.idle_pump", "status.heat_off"],
    absent: ["schematic.idle", "schematic.called", "schematic.burning_no_call", "schematic.burning_heating", "status.heat_burning"],
    water: { flow: false, valve: false, boilerPump: true, threeWay: false, reach: "none" },
    reasonsAbsent: ["below_threshold", "activation_delay", "boiler_fault"],
  },
  {
    // Row 10, three times: the flame is out, the boiler not called, rooms call (the sample's two
    // circuits both), the pump runs — "idle · the pump runs" and the water into both circuits; the
    // status line says why the boiler stands, in the plugin's own text (the Heat call's
    // `call_reason`), in place of "The boiler is not heating", and not the other two.
    name: "now-stands-threshold",
    query: "&flame=0&reason=below_threshold",
    words: ["schematic.idle_pump"],
    absent: ["schematic.idle", "schematic.burning_no_call", "status.heat_off"],
    water: { flow: true, valve: true, boilerPump: true, threeWay: true, reach: "all" },
    reasons: ["below_threshold"],
    reasonsAbsent: ["activation_delay", "boiler_fault"],
  },
  {
    name: "now-stands-delay",
    query: "&flame=0&reason=activation_delay",
    words: ["schematic.idle_pump"],
    absent: ["schematic.idle", "schematic.burning_no_call", "status.heat_off"],
    water: { flow: true, valve: true, boilerPump: true, threeWay: true, reach: "all" },
    reasons: ["activation_delay"],
    reasonsAbsent: ["below_threshold", "boiler_fault"],
  },
  {
    name: "now-stands-fault",
    query: "&flame=0&reason=boiler_fault",
    words: ["schematic.idle_pump"],
    absent: ["schematic.idle", "schematic.burning_no_call", "status.heat_off"],
    water: { flow: true, valve: true, boilerPump: true, threeWay: true, reach: "all" },
    reasons: ["boiler_fault"],
    reasonsAbsent: ["below_threshold", "activation_delay"],
  },
  {
    // W45 (rule M3): no pump signal picked, the burner burning, every circuit closed: no dashes, no
    // port green, the pump's mark green by the burner.
    name: "now-no-call-pump-not-picked",
    query: "&pump=none&calling=none",
    words: ["schematic.burning_no_call", "schematic.legend_no_pump"],
    absent: ["schematic.burning_heating", "schematic.legend_pump_unknown"],
    water: { flow: false, valve: false, boilerPump: true, threeWay: false, reach: "none" },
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
    // The same while the setpoint is still on its way to the curve's water (`ramp=1`): the widget
    // shows the setpoint sent beside the curve's water, with its reason.
    name: "now-called-unlit-ramp",
    query: "&flame=0&ramp=1",
    words: ["schematic.called", "status.heat_called"],
    absent: ["status.heat_burning"],
    widgetWords: ["dashboard.widget.boiler_now.curve", "dashboard.widget.boiler_now.sent"],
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
    water: { flow: true, valve: true, pump: true, reach: "all" },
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
    // W61 (plan-w61-enough-flow.md): VT calls, the limit of open valves holds heating off — the
    // openings together below what a start needs — and the burner is out: the drawing says the
    // heating waits, never that the boiler is called, and no circuit takes heat. The figures'
    // sentences are checked by the page's unit tests (frontend/src/open-valves.test.ts).
    name: "now-valves-held",
    query: "&flame=0&pump=off&valves=held",
    words: ["schematic.held_valves"],
    absent: [
      "schematic.called",
      "schematic.called_burner_unknown",
      "schematic.burning_heating",
      "schematic.takes_heat",
      "schematic.circulates_not_heated",
      "status.heat_called",
      "status.heat_called_unknown",
      "status.heat_burning",
      "schematic.held_locked",
    ],
  },
  {
    // W61: the same, locked: a valve that matters cannot be read.
    name: "now-valves-locked",
    query: "&flame=0&pump=off&valves=locked",
    words: ["schematic.held_locked"],
    absent: [
      "schematic.called",
      "schematic.called_burner_unknown",
      "schematic.burning_heating",
      "schematic.takes_heat",
      "schematic.circulates_not_heated",
      "status.heat_called",
      "status.heat_called_unknown",
      "status.heat_burning",
      "schematic.held_valves",
    ],
  },
  {
    // Rooms not known (no Calling for heat, R3): every circuit's rooms not seen (R4 row 12).
    // W45 (rows 4 and 5): no circuit is known closed, so the water moves — the headers to the
    // installation's last circuit, as before — and into no circuit.
    name: "now-rooms-unknown",
    query: "&rooms=0",
    words: ["schematic.burning_heating", "schematic.rooms_unknown"],
    absent: ["schematic.takes_heat", "schematic.no_heat", "schematic.burning_no_call"],
    water: { flow: true, valve: true, pump: true, boilerPump: true, threeWay: true, reach: "all" },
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
  // `pipes` (W45): every pipe, heated or still — the whole headers, to compare the dashes with.
  const found = { flow: [], valve: [], pump: [], pipes: [] };
  const wanted = { flow: "path.flow", valve: "path.valve.on", pump: "path.pump-mark.on", pipes: "path.pipe" };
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
  return {
    flow: found.flow.join(""),
    valve: found.valve.join(""),
    pump: found.pump.join(""),
    pipes: found.pipes.join(""),
  };

  function findDeep(scope, wanted) {
    for (const el of scope.querySelectorAll("*")) {
      if (el.matches(wanted)) return el;
      const inner = el.shadowRoot ? findDeep(el.shadowRoot, wanted) : null;
      if (inner) return inner;
    }
    return null;
  }
}

/** The boiler's own pump's mark, as the drawing makes it (schematic.ts, BOILER_PUMP_X 245, y 150). */
const BOILER_PUMP_MARK = "M239 143L253 150L239 157Z";
/** A port of the three-way valve at (300, 150): every one of its three ports passes through it. */
const THREE_WAY_PORT = "L300 150L";

const numbersOf = (source, pattern) => [...source.matchAll(pattern)].map((m) => Number(m[1]));

/** W45: where the heating side's dashes run, against where its headers run (the pipes, heated or
 * still): the supply header's end and the return header's start, each of the dashes and of the
 * whole header, and the circuits' supplies the dashes drop into. Strings of the drawing (schematic.ts,
 * the supply header at y 150, the return header at y 470). */
export function headerReach(water) {
  return {
    supplyEnd: numbersOf(water.flow, /M300 150H([\d.]+)/g)[0] ?? null,
    returnStart: numbersOf(water.flow, /M([\d.]+) 470H300/g)[0] ?? null,
    supplies: numbersOf(water.flow, /M([\d.]+) 150V/g),
    fullSupply: numbersOf(water.pipes, /M300 150H([\d.]+)/g)[0] ?? null,
    fullReturn: numbersOf(water.pipes, /M([\d.]+) 470H300/g)[0] ?? null,
  };
}

/** What is wrong with the water the drawing shows (`drawnWater`'s) against a case's `water`. */
export function waterProblems(nowCase, water) {
  if (!nowCase.water) return [];
  if (water == null) return ["the drawing is not on the page, its water cannot be read"];
  const names = { flow: "the white dashes", valve: "a green port on a valve", pump: "a green pump" };
  const problems = [];
  const { reach, boilerPump, threeWay, ...simple } = nowCase.water;
  for (const [key, expected] of Object.entries(simple)) {
    const drawn = water[key] !== "";
    if (drawn && !expected) problems.push(`draws ${names[key]} where this case draws no water moving`);
    if (!drawn && expected) problems.push(`does not draw ${names[key]} where this case draws the water moving`);
  }
  // W45: the boiler's own pump's mark, and the three-way valve's ports.
  if (boilerPump !== undefined && water.pump.includes(BOILER_PUMP_MARK) !== boilerPump) {
    problems.push(`${boilerPump ? "does not draw" : "draws"} the boiler's own pump green`);
  }
  if (threeWay !== undefined && water.valve.includes(THREE_WAY_PORT) !== threeWay) {
    problems.push(`${threeWay ? "does not draw" : "draws"} a port of the three-way valve green`);
  }
  // W45: where the headers' dashes end.
  if (reach !== undefined) {
    const r = headerReach(water);
    const near = (a, b) => a != null && b != null && Math.abs(a - b) < 0.01;
    if (r.fullSupply == null || r.fullReturn == null) {
      problems.push("the drawing's headers are not found, so where the dashes end cannot be read");
    } else if (reach === "none") {
      if (r.supplyEnd != null || r.returnStart != null || water.flow.includes("M210 150H300")) {
        problems.push("draws dashes on the heating side where no circuit takes water");
      }
    } else if (reach === "all") {
      if (!near(r.supplyEnd, r.fullSupply) || !near(r.returnStart, r.fullReturn)) {
        problems.push(`the headers' dashes stop at ${r.supplyEnd}/${r.returnStart}, not at the installation's last circuit (${r.fullSupply}/${r.fullReturn})`);
      }
    } else if (reach === "first") {
      const ends = r.supplies.length === 1 && near(r.supplyEnd, r.supplies[0]);
      if (!ends) problems.push(`the headers' dashes do not end at the one circuit the water moves into (end ${r.supplyEnd}, circuits ${r.supplies})`);
      if (r.supplyEnd != null && r.supplyEnd >= r.fullSupply) problems.push("the supply header's dashes run to the installation's last circuit");
      if (r.returnStart != null && r.returnStart >= r.fullReturn) problems.push("the return header's dashes run from the installation's last circuit");
    }
  }
  return problems;
}

/** W45, in the page: the boiler's body and the words inside it (the drawing's `.inside.wrap`),
 * through shadow roots: whether the words run out of the body — the layout checks skip
 * a drawing's own text. Returns what is wrong, as text; `null` where there is no such drawing. It
 * runs in the page: it holds its own helpers. */
export function boilerBodyProblems(selector) {
  const root = document.querySelector(selector) ?? findDeep(document, selector);
  if (!root) return null;
  const drawings = [];
  const find = (node) => {
    if (node.nodeType === Node.ELEMENT_NODE) {
      if (node.matches("vtherm-smart-boiler-schematic")) {
        drawings.push(node);
        return;
      }
      if (node.shadowRoot) find(node.shadowRoot);
    }
    for (const child of node.childNodes) find(child);
  };
  find(root);
  if (!drawings.length) return null;
  const problems = [];
  for (const drawing of drawings) {
    const scope = drawing.shadowRoot;
    const svg = scope?.querySelector("svg:not(.flame)");
    const words = scope?.querySelector(".inside.wrap");
    const box = svg?.viewBox?.baseVal;
    if (!svg || !box || !box.width || !words) {
      problems.push("the boiler's body or the words inside it are not in the drawing");
      continue;
    }
    const s = svg.getBoundingClientRect();
    const scale = s.width / box.width;
    // The boiler's body in the drawing's units: x 60 to 210, y 110 to 360 (schematic.ts).
    const b = {
      left: s.left + (60 - box.x) * scale,
      right: s.left + (210 - box.x) * scale,
      top: s.top + (110 - box.y) * scale,
      bottom: s.top + (360 - box.y) * scale,
    };
    // The words themselves, not their box: a long word may stand out of the box, never of the body.
    const range = document.createRange();
    range.selectNodeContents(words);
    const w = range.getBoundingClientRect();
    const text = words.textContent.trim();
    if (!text) problems.push("the boiler says nothing in its body");
    if (w.left < b.left - 1 || w.right > b.right + 1) problems.push(`the boiler's words “${text}” run out of its body sideways`);
    if (w.top < b.top - 1 || w.bottom > b.bottom + 1) problems.push(`the boiler's words “${text}” run out of its body at the top or bottom`);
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

const pluginTexts = {};

/** W45: the plugin's own text (not the page's) for a Heat call's `call_reason` — `pageText` does
 * not read these: the plugin's translations (`translations/<lang>.json`), under the Heat call's
 * `call_reason` states, which Home Assistant hands the page as its `loadBackendTranslation`. */
export function pluginText(lang, code) {
  pluginTexts[lang] ??= JSON.parse(
    readFileSync(join(ROOT, "custom_components/vtherm_smart_boiler/translations", `${lang}.json`), "utf8"),
  );
  const text = pluginTexts[lang]?.entity?.binary_sensor?.boiler_called?.state_attributes?.call_reason?.state?.[code];
  if (typeof text !== "string" || text === "") throw new Error(`no plugin text for the reason ${code} in ${lang}.json`);
  return text;
}

/** W46: the plugin's own text for a reason of Control state — `reasons.state.<code>` under the
 * sensor's attribute states, as `pluginText` reads the Heat call's. */
export function controlReasonText(lang, code) {
  pluginTexts[lang] ??= JSON.parse(
    readFileSync(join(ROOT, "custom_components/vtherm_smart_boiler/translations", `${lang}.json`), "utf8"),
  );
  const text = pluginTexts[lang]?.entity?.sensor?.control_state?.state_attributes?.reasons?.state?.[code];
  if (typeof text !== "string" || text === "") throw new Error(`no plugin text for the control reason ${code} in ${lang}.json`);
  return text;
}

const fold = (words) => words.replace(/\s+/g, " ").trim();

/** W46: what is wrong with the Overview's status reasons in `text` (deepText's), in a language: the
 * plugin's text of each `statusReasons` code must be there, and of each `statusReasonsAbsent` code
 * not — the hold of VT's "off" says its own reason, never `demand`'s. A case with neither has none to
 * check. The raw code of a wanted reason is never shown in its place. */
export function statusReasonProblems(nowCase, text, lang) {
  const wanted = nowCase.statusReasons ?? [];
  const ruledOut = nowCase.statusReasonsAbsent ?? [];
  if (!wanted.length && !ruledOut.length) return [];
  if (text == null) return ["the part to read is not on the page"];
  const joined = text.split(ITEM).map(fold).filter(Boolean).join(" ");
  const problems = [];
  for (const code of wanted) {
    const words = fold(controlReasonText(lang, code));
    if (!joined.includes(words)) problems.push(`missing: “${words}” (the plugin's text of the control reason ${code})`);
  }
  for (const code of ruledOut) {
    const words = fold(controlReasonText(lang, code));
    if (joined.includes(words)) problems.push(`says what this case rules out: “${words}” (the control reason ${code})`);
  }
  for (const code of wanted) {
    if (joined.includes(code)) problems.push(`shows the raw code of the control reason: ${code}`);
  }
  return problems;
}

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
  // W45: the reason the boiler stands, in the plugin's own words, said once the texts are loaded.
  for (const code of nowCase.reasons ?? []) {
    const words = fold(pluginText(lang, code));
    if (!joined.includes(words)) problems.push(`missing: “${words}” (the plugin's text of the reason ${code})`);
  }
  for (const code of nowCase.reasonsAbsent ?? []) {
    const words = fold(pluginText(lang, code));
    if (joined.includes(words)) problems.push(`says what this case rules out: “${words}” (the reason ${code})`);
  }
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
