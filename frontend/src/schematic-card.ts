// The installation (docs/en/development/plans/plan-i10-boiler-page.md, I10.3b): the schematic from
// schematic.ts, with the circuits taking water now. No rooms list: the rooms are VT's, on its own
// page (plan-i12-vtherm-api.md, decision 6). It shows; it changes nothing. The drawing is sized to what
// it holds (U4, the owner, 2026-12-07: about 1000 px high in a 2000-px window for one boiler and
// one radiator): its box grows with the circuits (`viewBoxOf`), drawn at most SCALE px a unit —
// WIDGET_SCALE in the dashboard's Boiler now (`scale`) — and centred; narrower where the card is.
import { LitElement, css, html, nothing, svg } from "lit";
import type { LiveInputs } from "./live";
import { localize } from "./localize";
import { circuitWords, legendWords, schematicView, type ViewBox } from "./schematic";
import type { HomeAssistant, Installation } from "./types";
import { userLocale } from "./time";

export const SCHEMATIC_TAG = "vtherm-smart-boiler-schematic";

/** Px a unit of the drawing at most: 1.0 (500 px high) on the page — the dashboard's Smart Boiler
 * tab is the page — and in the dashboard's Boiler now alike. The owner, 2026-12-13: at 0.6 (300 px
 * high, "a compact height", 2026-12-07) it was simply too small on a laptop, and smaller on the tab
 * than in Boiler now (0.8): the same in both places, its words up to 15.5 px and its values 17. A
 * narrower card draws it narrower: on a phone the card's width rules, and the drawing cannot reach
 * past the card's padding without its outer words coming within 16 px of the card's edge. Its
 * words keep at least 8 px (their clamp). */
export const SCALE = 1.0;
export const WIDGET_SCALE = SCALE;

/** The largest the drawing is drawn, in px: its box at its scale. A narrower card draws it
 * narrower, keeping its proportions. */
export function drawingSize(box: ViewBox, scale = SCALE): { width: number; height: number } {
  return { width: box.width * scale, height: box.height * scale };
}

const FLAME_PATH =
  "M12 3c1 3.5 5 5.5 5 10a5 5 0 0 1-10 0c0-2.2 1-3.6 2.2-4.8.3 1.6 1 2.6 2 3.1C11 9 11.3 6 12 3z";

/** A point of the drawing as a share of the box, for the labels laid over it. */
function percent(value: number, from: number, size: number): string {
  return `${(((value - from) / size) * 100).toFixed(2)}%`;
}

export class SmartBoilerSchematic extends LitElement {
  static properties = {
    hass: { attribute: false },
    installation: { attribute: false },
    scale: { type: Number },
    bare: { type: Boolean, reflect: true },
    past: { type: Boolean },
  };

  declare hass?: HomeAssistant;
  declare installation?: Installation;
  /** Px a unit at most: SCALE on the page, WIDGET_SCALE in the dashboard's Boiler now. */
  declare scale: number;
  /** The drawing and its legend only — no heading, no list of the circuits —, where the card
   * around it names the circuits itself (the dashboard's Boiler now, the owner, 2026-12-07). */
  declare bare: boolean;
  /** The states are a past moment's (the Overview's picked moment): Signal problems, which is
   * always today's, is then not read. Boiler now and the card used alone show now. */
  declare past: boolean;

  constructor() {
    super();
    this.scale = SCALE;
    this.bare = false;
    this.past = false;
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  private inputs(): LiveInputs | null {
    const hass = this.hass;
    if (!hass || !this.installation) return null;
    return {
      installation: this.installation,
      states: hass.states,
      language: userLocale(hass),
      t: (key, values) => this.t(key, values),
      stateText: (entity) => hass.formatEntityState?.(entity) ?? entity.state,
      past: this.past === true,
    };
  }

  render() {
    const inputs = this.inputs();
    if (!inputs) return nothing;
    const view = schematicView(inputs);
    const { paths } = view;
    const legend = legendWords(view.now);
    // A notice (no pump signal, or not known now) is a long sentence: it takes a line of its own,
    // in small type and close under the colours, so the card keeps within its height; the entry
    // for the dashes and the marks stays beside the colours where something is drawn moving.
    const noted = legend.note !== null;
    const taking = view.circuits.filter((c) => c.active).map((c) => c.name);
    const status = view.labels[1]?.text ?? "";
    const { box: b } = view;
    const box = `${b.x} ${b.y} ${b.width} ${b.height}`;
    const size = drawingSize(b, this.scale);
    return html`
      <section class="card">
        ${this.bare ? nothing : html`<h3>${this.t("schematic.title")}</h3>`}
        <div
          class="drawing"
          style=${`--sb-vbw: ${b.width}; --sb-vbh: ${b.height}; max-width: ${size.width}px`}
          role="img"
          aria-label=${[
            this.t("schematic.aria", {
              status,
              circuits: taking.length ? taking.join(", ") : this.t("schematic.nobody"),
            }),
            // W32: whose water the boiler gives now, as written under those circuits.
            ...view.circuits.flatMap((c) => (c.waterNow ? [`${c.name}: ${c.waterNow.text}.`] : [])),
            // W9: where only a valve held open for the pump lets the water through.
            ...view.circuits.flatMap((c) =>
              c.state === "held_open" ? [`${c.name}: ${this.t(circuitWords(c.state))}.`] : [],
            ),
          ].join(" ")}
        >
          <svg viewBox=${box} aria-hidden="true">
            <defs>
              <linearGradient id="sb-body" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#fbfbfa"></stop>
                <stop offset="1" stop-color="#b9b8b2"></stop>
              </linearGradient>
              <linearGradient id="sb-hot" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#e34948"></stop>
                <stop offset="1" stop-color="#2a78d6"></stop>
              </linearGradient>
              <linearGradient id="sb-still" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stop-color="#c9c8c2"></stop>
                <stop offset="1" stop-color="#8f8e88"></stop>
              </linearGradient>
            </defs>
            ${svg`
              <path class="body" d=${paths.body}></path>
              <path class="pipe gray" d=${paths.gray}></path>
              <path class="pipe blue" d=${paths.blue}></path>
              <path class="pipe red" d=${paths.red}></path>
              <path class="pipe mix" d=${paths.mix}></path>
              <path class="tap hot" d=${paths.tapHot}></path>
              <path class="tap cold" d=${paths.tapCold}></path>
              <path class="coil off" d=${paths.coilOff}></path>
              <path class="coil on" d=${paths.coilOn}></path>
              <path class="floor off" d=${paths.floorOff}></path>
              <path class="floor on" d=${paths.floorOn}></path>
              <path class="rad off" d=${paths.radOff}></path>
              <path class="rad on" d=${paths.radOn}></path>
              <path class="floor off" d=${paths.branchFloorOff}></path>
              <path class="floor on" d=${paths.branchFloorOn}></path>
              <path class="rad off" d=${paths.branchRadOff}></path>
              <path class="rad on" d=${paths.branchRadOn}></path>
              <path class="flow" d=${paths.flow}></path>
              <path class="arrow red" d=${paths.arrRed}></path>
              <path class="arrow blue" d=${paths.arrBlue}></path>
              <path class="valve off" d=${paths.valveOff}></path>
              <path class="valve on" d=${paths.valveOn}></path>
              ${paths.valveWarn ? svg`<path class="valve warn" d=${paths.valveWarn}></path>` : nothing}
              <path class="pump" d=${paths.pumps}></path>
              <path class="pump-mark off" d=${paths.pumpOff}></path>
              <path class="pump-mark on" d=${paths.pumpOn}></path>
            `}
          </svg>
          <svg
            class="flame ${view.flame ? "lit" : ""}"
            viewBox="0 0 24 24"
            aria-hidden="true"
            style="left: ${percent(135, b.x, b.width)}; top: ${percent(185, b.y, b.height)}; width: ${percent(40, 0, b.width)}"
          >
            <path d=${FLAME_PATH}></path>
          </svg>
          ${view.labels.map((label) => {
            const room = label.room == null ? "" : `; max-width: ${percent(label.room, 0, b.width)}`;
            const style = `left: ${percent(label.x, b.x, b.width)}; top: ${percent(label.y, b.y, b.height)}${room}`;
            if (label.detail != null) {
              // A circuit's name and how it is fed; a value keeps its unit on its line.
              const detail = label.detail.replace(/ (?=°)/g, " ");
              // There is room for one line more: a valve held open for the pump (W9) is said before
              // whose water it is; the tooltip has both.
              const { waterNow, heldOpen } = label;
              const more = [...(heldOpen ? [heldOpen] : []), ...(waterNow ? [waterNow.text] : [])];
              return html`<span
                class="text named${label.minor ? " minor" : ""}${label.small ? " small" : ""}${more.length ? " marked" : ""}"
                style=${style}
                title=${[label.text, label.full ?? label.detail, ...more].join("\n")}
                ><span class="name">${label.text}</span><span class="fed">${detail}</span>${heldOpen
                  ? html`<span class="water-now" data-held-open>${heldOpen}</span>`
                  : waterNow
                    ? html`<span class="water-now" data-water-now=${waterNow.basis}>${waterNow.brief}</span>`
                    : nothing}</span
              >`;
            }
            return label.caption
              ? html`<span class="captioned" style=${style}
                  ><span class="text">${label.caption}</span><span class="${label.kind}">${label.text}</span></span
                >`
              : html`<span
                  class="${label.kind}${label.minor ? " minor" : ""}${label.end ? " end" : ""}${label.start ? " start" : ""}${label.above ? " above" : ""}${label.small ? " small" : ""}${label.wrap ? " wrap" : ""}${label.pipe ? ` pipe ${label.pipe}` : ""}"
                  style=${style}
                  >${label.text}</span
                >`;
          })}
        </div>
        ${view.circuits.length && !this.bare
          ? html`<ul class="circuits">
              ${view.circuits.map(
                (circuit) => html`<li
                  class="${circuit.active ? "on" : ""}${circuit.mixing ? " mixing" : ""}${circuit.waterNow ? " marked" : ""}"
                >
                  <span class="strong">${circuit.name}</span>
                  <span class=${circuit.active ? "takes" : "muted"}>${this.t(circuitWords(circuit.state))}</span>
                  ${circuit.mixing || circuit.water
                    ? html`<span class="detail muted"
                        >${[
                          ...(circuit.mixing ? [circuit.mixing.fed, ...circuit.mixing.parts] : []),
                          ...(circuit.water ? [circuit.water] : []),
                        ].join(" · ")}</span
                      >`
                    : nothing}
                  ${circuit.waterNow
                    ? html`<span class="detail water-now" data-water-now=${circuit.waterNow.basis}
                        >${circuit.waterNow.text}</span
                      >`
                    : nothing}
                </li>`,
              )}
            </ul>`
          : nothing}
        ${view.warnings.length && !this.bare
          ? html`<ul class="warnings" role="status">
              ${view.warnings.map(
                (warning) => html`<li data-circuit=${warning.id}>
                  <span class="mark" aria-hidden="true">!</span
                  ><span>${this.t("schematic.mixing_warning", { name: warning.name, text: warning.text })}</span>
                </li>`,
              )}
            </ul>`
          : nothing}
        <div class=${noted ? "legend noted" : "legend"}>
          <span><i class="hot"></i>${this.t("schematic.legend_hot")}</span>
          <span><i class="mixed"></i>${this.t("schematic.legend_mixed")}</span>
          <span><i class="cold"></i>${this.t("schematic.legend_return")}</span>
          <span><i class="still"></i>${this.t(legend.still)}</span>
          ${legend.moving !== null ? html`<span>${this.t(legend.moving)}</span>` : nothing}
          ${legend.note !== null ? html`<span class="note">${this.t(legend.note)}</span>` : nothing}
        </div>
      </section>
    `;
  }

  static styles = css`
    :host {
      display: block;
      container: sb-card / inline-size;
      --sb-hot: #e34948;
      --sb-cold: #2a78d6;
      --sb-mix: #eb6834;
      --sb-still: #a9a8a2;
      --sb-line: #6b6964;
      --sb-pump: #1f9d3a;
    }
    .card {
      background: var(--card-background-color, #fff);
      border-radius: var(--ha-card-border-radius, 12px);
      box-shadow: var(--ha-card-box-shadow, none);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      padding: 16px;
      box-sizing: border-box;
      min-width: 0;
    }
    /* VD3: inside a widget of the VTherm Dashboard, which draws the card itself — no box of its
       own (the attribute "plain"). */
    :host([plain]) .card {
      background: none;
      border: 0;
      border-radius: 0;
      box-shadow: none;
      padding: 0;
    }
    h3 {
      margin: 0 0 6px;
      font-size: 16px;
      font-weight: 600;
    }
    /* Its box's proportions, at most its size (the inline max-width), centred. Its words are
       sized in its own units (--sb-u, a unit of the box in px), as at 1000 px for a box 1000 wide,
       so they keep their place on the drawing at any size. */
    .drawing {
      position: relative;
      width: 100%;
      margin: 0 auto;
      aspect-ratio: var(--sb-vbw, 1000) / var(--sb-vbh, 500);
      container: sb-drawing / inline-size;
      --sb-u: calc(100cqw / var(--sb-vbw, 1000));
    }
    .drawing > svg:first-child {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
    }
    .body {
      fill: url(#sb-body);
      stroke: var(--sb-line);
      stroke-width: 1.5;
    }
    .pipe {
      fill: none;
      stroke-width: 7;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
    .pipe.red {
      stroke: var(--sb-hot);
    }
    .pipe.blue {
      stroke: var(--sb-cold);
    }
    .pipe.mix {
      stroke: var(--sb-mix);
    }
    .pipe.gray {
      stroke: var(--sb-still);
    }
    /* The house's own hot and cold water at the tank: thinner than the heating's pipes, and still. */
    .tap {
      fill: none;
      stroke-width: 4;
      stroke-linecap: round;
    }
    .tap.hot {
      stroke: var(--sb-hot);
    }
    .tap.cold {
      stroke: var(--sb-cold);
    }
    .flow {
      fill: none;
      stroke: rgba(255, 255, 255, 0.9);
      stroke-width: 2.5;
      stroke-linecap: round;
      stroke-linejoin: round;
      stroke-dasharray: 3 13;
      animation: flow 0.8s linear infinite;
    }
    @keyframes flow {
      to {
        stroke-dashoffset: -32;
      }
    }
    @media (prefers-reduced-motion: reduce) {
      .flow {
        animation: none;
      }
    }
    .coil,
    .floor {
      fill: none;
      stroke-linejoin: round;
      stroke-linecap: round;
    }
    .coil {
      stroke-width: 4;
    }
    .floor {
      stroke-width: 6;
    }
    /* Water cooling along its way, as in a floor's loop: red where it comes in, blue where it leaves. */
    .coil.on,
    .floor.on {
      stroke: url(#sb-hot);
    }
    .coil.off,
    .floor.off {
      stroke: var(--sb-still);
    }
    .rad {
      stroke: var(--sb-line);
      stroke-width: 1;
    }
    .rad.on {
      fill: url(#sb-hot);
    }
    .rad.off {
      fill: url(#sb-still);
    }
    .arrow.red {
      fill: var(--sb-hot);
    }
    .arrow.blue {
      fill: var(--sb-cold);
    }
    .valve {
      stroke: var(--sb-line);
      stroke-width: 1;
    }
    .valve.on {
      fill: var(--sb-pump);
    }
    .valve.off {
      fill: #d6d5cf;
    }
    /* I28.5: a mixing valve closed for safety, or one that does not close. */
    .valve.warn {
      fill: var(--sb-hot);
    }
    .pump {
      fill: #f4f4f2;
      stroke: var(--sb-line);
      stroke-width: 1.5;
    }
    .pump-mark.on {
      fill: var(--sb-pump);
    }
    .pump-mark.off {
      fill: var(--sb-still);
    }
    .flame {
      position: absolute;
      height: auto;
      aspect-ratio: 1;
      transform: translate(-50%, -50%);
      fill: none;
      stroke: var(--sb-still);
      stroke-width: 2;
      stroke-linecap: round;
      stroke-linejoin: round;
      pointer-events: none;
    }
    .flame.lit {
      stroke: var(--state-climate-heat-color, #ff8100);
    }
    .text,
    .value,
    .captioned {
      position: absolute;
      transform: translate(-50%, -50%);
      white-space: nowrap;
      pointer-events: none;
    }
    .text,
    .inside {
      position: absolute;
      transform: translate(-50%, -50%);
      white-space: nowrap;
      pointer-events: none;
      font-size: clamp(8px, calc(15.5 * var(--sb-u)), 12px);
    }
    .text.end {
      transform: translate(-100%, -50%);
    }
    .text.start {
      transform: translate(0, -50%);
    }
    /* A value standing on its point: the flow's badge over the boiler's pump (I15). */
    .value.above {
      transform: translate(-50%, -100%);
    }
    /* I28.5: a value starting at its point: the mixed water right of its valve. */
    .value.start {
      transform: translate(0, -50%);
    }
    /* An emitter's name under it, in a circuit feeding both. */
    .text.small {
      font-size: clamp(7px, calc(13 * var(--sb-u)), 10.5px);
    }
    /* The boiler's state wraps inside its body (150 of the drawing's 1000 wide) at any width. */
    .inside.wrap {
      font-size: clamp(7.5px, calc(15.5 * var(--sb-u)), 12px); /* a long word still fits the boiler's body */
      white-space: normal;
      width: 13%;
      text-align: center;
      line-height: 1.15;
    }
    /* A pipe's name right of the tank: hangs below its pipe or stands on it, wrapping to the room
       between the tank and the circuits (its max-width). */
    .text.pipe {
      transform: none;
      white-space: normal;
      line-height: 1.15;
    }
    .text.pipe.above {
      transform: translateY(-100%);
    }
    /* A circuit's name and how it is fed: one block hanging under the return pipe, centred on the
       circuit and wrapping to its share of the width (its max-width). A name past two lines, how it
       is fed past three (four in the smaller words of four or five circuits), or a word wider than
       the share, is cut with an ellipsis; the whole text is the block's tooltip. Five lines, six
       smaller, fit between the return pipe and the drawing's bottom. */
    .text.named {
      transform: translate(-50%, 0);
      width: max-content;
      white-space: normal;
      text-align: center;
      line-height: 1.1;
      pointer-events: auto;
    }
    .named > span {
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 2;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .named > .fed {
      -webkit-line-clamp: 3;
    }
    .named.small > .fed {
      -webkit-line-clamp: 4;
    }
    /* W32: whose water the boiler gives now, one line under how the circuit is fed; the name then
       keeps to one, so the block still ends above the drawing's bottom. */
    .named.marked > .name,
    .named > .water-now {
      -webkit-line-clamp: 1;
    }
    .water-now {
      color: var(--primary-text-color);
      font-weight: 600;
    }
    /* A value with its name above it, as one block. */
    .captioned {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 2px;
    }
    .captioned > span {
      position: static;
      transform: none;
    }
    .text {
      color: var(--secondary-text-color);
    }
    .inside {
      color: #3d3c38; /* the boiler's body is light in every theme */
    }
    .value {
      background: #1d1d1c;
      color: #fff;
      font-weight: 600;
      /* Its least size the card's to raise (--sb-value-min): the dashboard's, on a phone. */
      font-size: clamp(var(--sb-value-min, 9px), calc(17 * var(--sb-u)), 13px);
      padding: 0.22em 0.6em;
      border-radius: 6px;
      box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.18);
      font-variant-numeric: tabular-nums;
    }
    /* The circuits by name, in a narrow card only: there the drawing leaves its labels out, so
       they would overlap. */
    .circuits {
      display: none;
      list-style: none;
      margin: 6px 0 0;
      padding: 0;
      flex-direction: column;
      gap: 4px;
      font-size: 13px;
    }
    .circuits li {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 8px;
      padding: 4px 8px;
      border-radius: 8px;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    }
    .circuits li.on {
      border-color: var(--sb-mix);
    }
    /* I28.5: a mixing valve the plugin runs: what its drive does, on a line of its own. */
    .circuits li.mixing,
    .circuits li.marked {
      flex-wrap: wrap;
    }
    .circuits .detail {
      flex-basis: 100%;
      min-width: 0;
      overflow-wrap: anywhere;
      font-size: 12px;
    }
    /* I28.5: a safety close and a valve that does not close, plainly, at any width. */
    .warnings {
      list-style: none;
      margin: 8px 0 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 4px;
      font-size: 13px;
    }
    .warnings li {
      display: flex;
      align-items: baseline;
      gap: 8px;
      padding: 6px 10px;
      border-radius: 8px;
      color: var(--primary-text-color);
      background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
      border: 1px solid var(--error-color, #db4437);
      overflow-wrap: anywhere;
    }
    .warnings .mark {
      flex: none;
      font-weight: 700;
      color: var(--error-color, #db4437);
    }
    @container sb-card (max-width: 480px) {
      .minor {
        display: none;
      }
      .circuits {
        display: flex;
      }
    }
    .takes {
      color: var(--sb-mix);
    }
    .strong {
      font-weight: 600;
    }
    .muted {
      color: var(--secondary-text-color);
      font-weight: 500;
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      justify-content: center; /* under the drawing, which is centred */
      text-align: center;
      gap: 6px 16px;
      font-size: 12px;
      color: var(--secondary-text-color);
      padding: 12px 2px 0;
    }
    /* A narrow card's legend compact: its four colours on one line. */
    @container sb-card (max-width: 480px) {
      .legend {
        gap: 2px 10px;
        font-size: 11px;
        padding-top: 8px;
      }
    }
    .legend.noted {
      gap: 2px 16px;
      padding-top: 8px;
    }
    .legend .note {
      flex: 0 0 100%;
      justify-content: center;
      font-size: 11px;
      line-height: 1.25;
    }
    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .legend i {
      display: inline-block;
      width: 16px;
      height: 5px;
      border-radius: 3px;
    }
    .legend .hot {
      background: var(--sb-hot);
    }
    .legend .mixed {
      background: var(--sb-mix);
    }
    .legend .cold {
      background: var(--sb-cold);
    }
    .legend .still {
      background: var(--sb-still);
    }
  `;
}

if (!customElements.get(SCHEMATIC_TAG)) {
  customElements.define(SCHEMATIC_TAG, SmartBoilerSchematic);
}
