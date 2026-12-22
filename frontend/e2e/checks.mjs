// The layout checks both browser tests run in the page (docs/en/development/plans/
// plan-u-dashboard-ui.md, "The automated tests", T2 and T3). `layoutProblems` is handed to the
// browser whole (Playwright's `page.evaluate`), so it uses nothing from outside its body; it
// returns the problems found, each a sentence.
//
// What is checked, in the plugin's own parts only (an element named `vtherm-smart-boiler-…` and
// everything inside it) — the dashboard's own parts are its author's:
// - a card — one of the plugin's (`section.card`, `.card`, `ha-card`) or the dashboard's box
//   around one of the plugin's widgets — holds everything inside it: nothing reaches past its
//   sides, nothing is cut at its bottom;
// - a box that cuts what does not fit cuts text only with an ellipsis, and no word is broken
//   across two lines;
// - a box scrolls sideways only on a narrow screen (a table on a phone);
// - text and controls stand at least CARD_INSET_PX inside every card that holds them — one that
//   draws a box (a border or a background), the dashboard's box around one of the plugin's
//   widgets too —, on the left and on the right, where they show (not what a box cuts away);
// - no raw placeholder ("{now}") is shown: every text has its values filled in;
// - the cards side by side in a row of a grid, or of a row that wraps, are equally tall — the
//   dashboard's widget boxes too, in a row holding one of the plugin's;
// - each installation schematic is no taller than its bound for its number of circuits, and its
//   drawing no taller than the drawing's own bound;
// - each of the plugin's pages in the dashboard — one it shows in its content area, beside its
//   left menu — starts PAGE_GUTTER_PX from that menu (from the screen's edge on a phone, where
//   the menu folds away) and ends as far from the right edge, as the dashboard's own pages, and
//   nothing in it reaches into that gutter;
// - the page itself is no wider than the screen.

/** Below this screen width a box may scroll sideways inside its card (a table on a phone). */
export const SIDEWAYS_SCROLL_BELOW_PX = 600;

/** The Boiler page's cards' inner spacing (their padding, `.card` in each view): text and
 * controls stand at least this far inside the card that holds them, on the left and the right,
 * as in the dashboard's own widgets (`vtherm-widget-card`, 16 px). */
export const CARD_INSET_PX = 16;

/** The gutter of the VTherm Dashboard's own pages (0.3.1, its Configuration pages: their own
 * 16-px padding, measured at 1280 and 390 px), which a plugin's page draws itself — the dashboard
 * gives it the bare content area. Its value is written again in `layoutProblems`, which the
 * browser runs alone. */
export const PAGE_GUTTER_PX = 16;

/** U4: the schematic "sized to its content and growing with the circuits, not the width" — its
 * card's height at most, in px, by the number of circuits it draws, at any width: its drawing
 * (SCHEMATIC_DRAWING_MAX_PX) with its heading and its legend, and on a narrow screen the list of
 * its circuits (about 30 px each), which there stands for the names the drawing leaves out.
 * Measured with 1.0 px a unit (the owner, 2026-12-13; 0.6 before): 585 px on a desktop whatever
 * the circuits; at 390 px the card's width rules, about 390–410. */
export const SCHEMATIC_MAX_HEIGHT_PX = { 1: 600, 2: 600, 4: 600 };

/** The schematic's drawing itself, in px at most, at any width: its box is 500 units high, drawn
 * at most 1.0 px a unit on the page (`schematic-card.ts`, SCALE) — the owner, 2026-12-13: at 0.6
 * (300 px, "a compact height", 2026-12-07) simply too small on a laptop. */
export const SCHEMATIC_DRAWING_MAX_PX = 500;

/** The schematic in the dashboard's Boiler now (plan-b-dashboard-boiler-now.md), in px at most, for
 * the sample's two circuits: its drawing at the page's 1.0 px a unit (WIDGET_SCALE, the same as
 * the dashboard's Smart Boiler tab, the owner, 2026-12-13), 500 px, with its legend under it —
 * measured 526. */
export const SCHEMATIC_WIDGET_MAX_HEIGHT_PX = 540;
export const SCHEMATIC_WIDGET_DRAWING_MAX_PX = 500;

/** The checks, run in the page. `options`: `{ circuits, schematicMax, drawingMax, inset,
 * sidewaysScroll }` — the schematic's number of circuits, its bound and its drawing's, the least
 * inset of text in a card, and whether a box may scroll sideways. */
export function layoutProblems(options) {
  const problems = [];
  const TOLERANCE = 1;
  const OURS = "vtherm-smart-boiler-";
  const isOurs = (el) => el.localName.startsWith(OURS);
  const style = (el) => getComputedStyle(el);
  // Drawn on the screen: not a text for screen readers only (a 1-px box, or clipped away), nor a
  // dialog over the page.
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width <= 1 || r.height <= 1) return false;
    const s = style(el);
    if (s.position === "absolute" && s.clip !== "auto" && s.clip !== "") return false;
    return s.visibility !== "hidden" && Number(s.opacity) !== 0 && s.position !== "fixed";
  };
  // The elements drawn inside an element: its shadow root's, else its own; a slot's, those it
  // shows — assigned to it, else its own.
  const drawn = (el) => {
    if (el.shadowRoot) return el.shadowRoot.children;
    if (el.localName === "slot" && el.assignedNodes().length) return el.assignedElements({ flatten: true });
    return el.children;
  };
  const children = (el) => [...drawn(el)].filter((child) => !["style", "script", "template", "link"].includes(child.localName));
  const text = (el) => (el.textContent ?? "").replace(/\s+/g, " ").trim();
  const name = (el) => {
    const cls = typeof el.className === "string" && el.className.trim() ? `.${el.className.trim().split(/\s+/)[0]}` : "";
    const words = text(el);
    return `${el.localName}${cls}${words ? ` "${words.length > 50 ? `${words.slice(0, 50)}…` : words}"` : ""}`;
  };
  /** The plugin's element an element belongs to, for the report. */
  const owner = (el) => {
    for (let e = el; e; e = e.assignedSlot ?? e.parentElement ?? e.getRootNode().host) if (isOurs(e)) return e.localName;
    return "";
  };
  // Where an element shows: its box where it holds elements or draws a background or a border,
  // else its text.
  const painted = (s) =>
    s.backgroundImage !== "none" ||
    !/^(transparent|rgba\(0, 0, 0, 0\))$/.test(s.backgroundColor) ||
    ["Top", "Right", "Bottom", "Left"].some((side) => parseFloat(s[`border${side}Width`]) > 0);
  const extent = (el) => {
    if (el.children.length || !text(el) || painted(style(el))) return el.getBoundingClientRect();
    const range = document.createRange();
    range.selectNodeContents(el);
    return range.getBoundingClientRect();
  };
  const scrolls = (s) => s === "auto" || s === "scroll";
  const clips = (s) => s === "hidden" || s === "clip";
  const isCard = (el) => el.localName === "ha-card" || el.classList.contains("card");

  // Every element of the page, with whether it is the plugin's.
  const all = [];
  const walk = (el, ours) => {
    if (el.localName === "svg") {
      all.push({ el, ours });
      return;
    }
    const mine = ours || isOurs(el);
    all.push({ el, ours: mine });
    for (const child of children(el)) walk(child, mine);
  };
  for (const child of document.body.children) walk(child, false);
  const ourElements = all.filter((found) => found.ours && found.el.localName !== "svg").map((found) => found.el);

  // The dashboard's boxes around the plugin's widgets in its widget grid: `ha-card.widget` once
  // Home Assistant's elements are defined (the harness's stand-ins, the real frontend), else its
  // fallback `div.widget`.
  const widgetBoxes = all
    .map((found) => found.el)
    .filter((el) => ["div", "ha-card"].includes(el.localName) && el.classList.contains("widget") && el.getRootNode().host?.localName === "vtherm-widgets")
    .filter((box) => all.some((found) => found.ours && box.contains(found.el.getRootNode().host ?? found.el)));
  const ourCards = ourElements.filter((el) => isCard(el) && shown(el));

  // A card holds everything inside it: nothing past its sides; a box that cuts or scrolls is
  // checked itself, not what it holds.
  const reported = new Set();
  const holds = (card, label) => {
    const c = card.getBoundingClientRect();
    const visit = (el) => {
      for (const child of children(el)) {
        if (!shown(child) || child.localName === "svg") continue;
        const r = extent(child);
        const out = Math.max(c.left - r.left, r.right - c.right);
        if (out > TOLERANCE && !reported.has(child)) {
          reported.add(child);
          problems.push(`${owner(child) || label}: ${name(child)} reaches ${Math.round(out)} px past the side of its card`);
          continue;
        }
        const s = style(child);
        if (clips(s.overflowX) || scrolls(s.overflowX)) continue;
        visit(child);
      }
    };
    visit(card);
    const s = style(card);
    if ((clips(s.overflowY) || clips(s.overflow)) && card.scrollHeight > card.clientHeight + TOLERANCE) {
      problems.push(`${label}: ${card.scrollHeight - card.clientHeight} px of it cut at the bottom of its card`);
    }
  };
  for (const box of widgetBoxes) {
    if (!shown(box)) continue;
    const inside = all.find((found) => found.ours && box.contains(found.el.getRootNode().host ?? found.el) && isOurs(found.el));
    holds(box, `the widget ${inside ? inside.el.localName : ""}`.trim());
  }
  for (const card of ourCards) holds(card, owner(card));

  // Cut text: a box that cuts without an ellipsis, a word broken across two lines; sideways
  // scrolling on a wide screen.
  for (const el of ourElements) {
    if (!shown(el)) continue;
    const s = style(el);
    const ownText = [...el.childNodes].some((node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim());
    if (clips(s.overflowX) && el.scrollWidth > el.clientWidth + TOLERANCE && !(ownText && s.textOverflow === "ellipsis")) {
      problems.push(`${owner(el)}: ${name(el)} cut on the right by ${el.scrollWidth - el.clientWidth} px${ownText ? ", without an ellipsis" : ""}`);
    }
    if (ownText && clips(s.overflowY) && el.scrollHeight > el.clientHeight + TOLERANCE && s.webkitLineClamp === "none") {
      problems.push(`${owner(el)}: ${name(el)} cut at the bottom by ${el.scrollHeight - el.clientHeight} px`);
    }
    if (!options.sidewaysScroll && scrolls(s.overflowX) && el.scrollWidth > el.clientWidth + TOLERANCE) {
      problems.push(`${owner(el)}: ${name(el)} scrolls sideways by ${el.scrollWidth - el.clientWidth} px on a wide screen`);
    }
    for (const node of el.childNodes) {
      if (node.nodeType !== Node.TEXT_NODE || !node.textContent.trim()) continue;
      const whole = document.createRange();
      whole.selectNodeContents(node);
      if (whole.getClientRects().length < 2) continue;
      for (const match of node.textContent.matchAll(/[^\s\-–—/]{2,}/g)) {
        const range = document.createRange();
        range.setStart(node, match.index);
        range.setEnd(node, match.index + match[0].length);
        const tops = new Set([...range.getClientRects()].filter((r) => r.width > 0).map((r) => Math.round(r.top)));
        if (tops.size > 1) problems.push(`${owner(el)}: the word "${match[0]}" broken across two lines in ${name(el)}`);
      }
    }
  }

  // Text and controls inside their card: at least `inset` from its sides, inside its border — in
  // every card holding them that draws a box (a border or a background), the dashboard's box
  // around one of the plugin's widgets too; a card drawn without one ("plain", inside the
  // dashboard's widget) leaves it to the box around it. A text counts where its words are; a
  // control where its box draws a background or a border (a field always), else where its words
  // are. What a box cuts or scrolls away is not seen: only what shows counts. Past the side is
  // "reaches past the side of its card", above.
  if (options.inset) {
    const FIELDS = ["input", "select", "textarea"];
    const ROLES = ["button", "link", "switch", "slider", "checkbox", "radio", "tab", "combobox"];
    const isControl = (el) =>
      FIELDS.includes(el.localName) ||
      el.localName === "button" ||
      (el.localName === "a" && el.hasAttribute("href")) ||
      ROLES.includes(el.getAttribute("role") ?? "");
    // The text nodes drawn right inside an element: its shadow root's, else its own; a slot's,
    // those assigned to it.
    const ownTexts = (el) => {
      const nodes =
        el.localName === "slot" && el.assignedNodes().length
          ? el.assignedNodes({ flatten: true })
          : [...(el.shadowRoot ?? el).childNodes];
      return nodes.filter((node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim());
    };
    const seen = new Set();
    const keepsInset = (card, label) => {
      const c = card.getBoundingClientRect();
      const cs = style(card);
      const left = c.left + parseFloat(cs.borderLeftWidth);
      const right = c.right - parseFloat(cs.borderRightWidth);
      const measure = (el, rects, clip) => {
        let worst = null;
        for (const r of rects) {
          const from = Math.max(r.left, clip.left);
          const to = Math.min(r.right, clip.right);
          if (r.width <= 0.5 || to - from <= 0.5) continue;
          for (const [side, gap] of [["left", from - left], ["right", right - to]]) {
            if (gap >= -TOLERANCE && gap < options.inset - TOLERANCE && (!worst || gap < worst.gap)) worst = { side, gap };
          }
        }
        if (!worst || seen.has(el)) return;
        seen.add(el);
        problems.push(`${owner(el) || label}: ${name(el)} ${Math.round(worst.gap)} px from the ${worst.side} side of its card, under ${options.inset} px`);
      };
      const visit = (el, clip) => {
        const s = style(el);
        let inner = clip;
        if (el !== card && (clips(s.overflowX) || scrolls(s.overflowX))) {
          const r = el.getBoundingClientRect();
          inner = { left: Math.max(clip.left, r.left), right: Math.min(clip.right, r.right) };
        }
        const texts = ownTexts(el);
        if (texts.length) {
          const rects = texts.flatMap((node) => {
            const range = document.createRange();
            range.selectNodeContents(node);
            return [...range.getClientRects()];
          });
          measure(el, rects, inner);
        }
        for (const child of children(el)) {
          if (!shown(child) || child.localName === "svg") continue;
          if (isControl(child) && (FIELDS.includes(child.localName) || painted(style(child)))) {
            measure(child, [child.getBoundingClientRect()], inner);
            continue;
          }
          visit(child, inner);
        }
      };
      visit(card, { left: -Infinity, right: Infinity });
    };
    for (const box of widgetBoxes) {
      if (!shown(box)) continue;
      const inside = all.find((found) => found.ours && box.contains(found.el.getRootNode().host ?? found.el) && isOurs(found.el));
      keepsInset(box, `the widget ${inside ? inside.el.localName : ""}`.trim());
    }
    for (const card of ourCards) if (painted(style(card))) keepsInset(card, owner(card));
  }

  // The pages' gutter: each page of the plugin's the dashboard shows in its content area (`main`
  // in its panel: the nearest contribution around the page is its child; a widget's sits in the
  // widget's box) laid out from PAGE_GUTTER_PX right of the left menu to as far from the right
  // edge of that area (the screen's, less a scroll bar), and nothing shown in it closer to either.
  const GUTTER = 16; // PAGE_GUTTER_PX
  // An element's parent across shadow roots and slots.
  const parentOf = (el) => el.assignedSlot ?? el.parentElement ?? el.getRootNode().host ?? null;
  const panel = document.querySelector("vtherm-dashboard-panel");
  const content = panel?.shadowRoot?.querySelector("main");
  if (panel && !content) problems.push("the dashboard's content area (main) not found: the pages' gutter not checked");
  const pages = content
    ? ourElements.filter((el) => {
        if (!isOurs(el) || (parentOf(el) && owner(parentOf(el)))) return false;
        let e = parentOf(el);
        while (e && e.localName !== "vtherm-contribution") e = parentOf(e);
        return e !== null && parentOf(e) === content;
      })
    : [];
  for (const page of pages.filter(shown)) {
    const area = content.getBoundingClientRect();
    const menu = panel.shadowRoot.querySelector("vtherm-side-menu");
    const menuRight = menu && shown(menu) ? menu.getBoundingClientRect().right : null;
    const besideMenu = menuRight !== null && menuRight <= area.left + content.clientLeft + TOLERANCE;
    const start = besideMenu ? menuRight : area.left + content.clientLeft;
    const end = area.left + content.clientLeft + content.clientWidth;
    const from = besideMenu ? "the dashboard's menu" : "the left edge of the screen";
    const boxes = children(page).filter(shown).map((child) => child.getBoundingClientRect());
    if (!boxes.length) continue;
    const left = Math.min(...boxes.map((r) => r.left)) - start;
    const right = end - Math.max(...boxes.map((r) => r.right));
    if (Math.abs(left - GUTTER) > TOLERANCE) {
      problems.push(`${page.localName}: starts ${Math.round(left)} px from ${from}, not ${GUTTER} px as the dashboard's own pages`);
    }
    if (Math.abs(right - GUTTER) > TOLERANCE) {
      problems.push(`${page.localName}: ends ${Math.round(right)} px from the right edge, not ${GUTTER} px as the dashboard's own pages`);
    }
    // A page laid out in its gutter: nothing inside closer to the edges (what a box cuts or
    // scrolls sideways is that box's).
    if (Math.abs(left - GUTTER) > TOLERANCE || Math.abs(right - GUTTER) > TOLERANCE) continue;
    const inside = (el) => {
      for (const child of children(el)) {
        if (!shown(child)) continue;
        const r = extent(child);
        const near = [
          ["left", r.left - start],
          ["right", end - r.right],
        ].find(([, gap]) => gap < GUTTER - TOLERANCE);
        if (near) {
          problems.push(`${owner(child)}: ${name(child)} ${Math.round(near[1])} px from the ${near[0]} edge, inside the page's ${GUTTER}-px gutter`);
          continue;
        }
        const s = style(child);
        if (child.localName === "svg" || clips(s.overflowX) || scrolls(s.overflowX)) continue;
        inside(child);
      }
    };
    inside(page);
  }

  // No raw placeholder: a text shown with "{name}" still in it — a field's value or hint too.
  for (const el of ourElements) {
    if (!shown(el)) continue;
    const texts = [...el.childNodes].filter((node) => node.nodeType === Node.TEXT_NODE).map((node) => node.textContent);
    if (el.localName === "input" || el.localName === "textarea") texts.push(el.value, el.placeholder);
    for (const text of texts) {
      for (const match of text.matchAll(/\{[a-z_][a-z0-9_]*\}/g)) {
        problems.push(`${owner(el)}: the raw placeholder ${match[0]} shown in ${name(el)}`);
      }
    }
  }

  // Rows of cards: equally tall.
  const cardOf = (item, depth = 0) => {
    if (isCard(item)) return item;
    if (depth > 4) return null;
    const visible = children(item).filter(shown);
    if (item.shadowRoot || visible.length === 1) {
      for (const child of visible) {
        const found = cardOf(child, depth + 1);
        if (found) return found;
      }
    }
    return null;
  };
  const rows = (items) => {
    const byTop = new Map();
    for (const item of items) {
      const top = Math.round(item.getBoundingClientRect().top);
      const key = [...byTop.keys()].find((t) => Math.abs(t - top) <= TOLERANCE) ?? top;
      byTop.set(key, [...(byTop.get(key) ?? []), item]);
    }
    return [...byTop.values()].filter((row) => row.length > 1);
  };
  const unequal = (cards, label) => {
    const heights = cards.map((card) => Math.round(card.getBoundingClientRect().height));
    if (Math.max(...heights) - Math.min(...heights) > TOLERANCE) {
      problems.push(`${label}: cards side by side of different heights (${heights.join(", ")} px): ${cards.map((card) => name(card).slice(0, 40)).join(" | ")}`);
    }
  };
  for (const grid of all.map((found) => found.el).filter((el) => el.localName === "vtherm-widgets")) {
    for (const row of rows(children(grid).filter(shown))) {
      if (row.some((box) => widgetBoxes.includes(box))) unequal(row, "the dashboard's widgets");
    }
  }
  for (const el of ourElements) {
    const s = style(el);
    const grid = s.display === "grid" || s.display === "inline-grid";
    const wrapping = (s.display === "flex" || s.display === "inline-flex") && s.flexWrap === "wrap" && s.flexDirection.startsWith("row");
    if (!grid && !wrapping) continue;
    for (const row of rows(children(el).filter(shown))) {
      const cards = row.map((item) => cardOf(item));
      if (cards.every(Boolean)) unequal(cards, owner(el));
    }
  }

  // The schematics' height, and their drawings'.
  for (const schematic of ourElements.filter((el) => el.localName === `${OURS}schematic` && shown(el))) {
    const height = Math.round(schematic.getBoundingClientRect().height);
    if (options.schematicMax && height > options.schematicMax) {
      problems.push(`schematic: ${height} px tall for ${options.circuits} circuit(s), above its ${options.schematicMax} px`);
    }
    const drawing = schematic.shadowRoot?.querySelector(".drawing");
    const drawn = drawing ? Math.round(drawing.getBoundingClientRect().height) : 0;
    if (options.drawingMax && drawn > options.drawingMax + TOLERANCE) {
      problems.push(`schematic: its drawing ${drawn} px tall, above its ${options.drawingMax} px`);
    }
  }

  if (document.documentElement.scrollWidth > window.innerWidth) {
    problems.push(`the page is ${document.documentElement.scrollWidth} px wide on a ${window.innerWidth} px screen`);
  }
  return problems;
}
