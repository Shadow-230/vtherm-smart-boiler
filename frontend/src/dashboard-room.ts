// The widget "This room and the boiler" on each VT thermostat's overview in the VTherm Dashboard
// (docs/en/development/plans/plan-vd-vtherm-dashboard.md, VD5). The dashboard hands it `hass`,
// `narrow` and the thermostat's VT config entry; it asks the plugin's `zone` command for the room
// — whether it calls for heat, whether VT's central boiler counts it, its circuit, whether it needs
// heat most there, how far below its setpoint it is, its window; W32, in a house where anyone has
// water other than the main curve's: what the room's water is, whom the boiler's water is for now,
// and that VT gives nothing for the room — and asks again on the plugin's own clock, never at each
// change of `hass`. A thermostat VT's central boiler leaves out gets one grey line saying so, and
// where to change it in VT. Display only: it draws no card of its own and changes nothing.
//
// What the plugin last answered is kept by thermostat, outside the element: the dashboard may
// draw a widget anew whenever another one hides, and the new one shows the answer at once. The
// contribution's visibility condition reads it (`dashboard/room.ts`): an entry the plugin cannot
// match, or the plugin not running, hides the widget for a while, then it asks again.
import { LitElement, css, html, nothing, type PropertyValues, type TemplateResult } from "lit";
import { ROOM_WIDGET_TAG } from "./dashboard/tags";
import { IncompleteAnswer, errorInfo, errorText } from "./errors";
import { formatDifference } from "./format";
import { localize } from "./localize";
import { Reconnect } from "./reconnect";
import { circuitTitle } from "./schematic";
import { DOMAIN } from "./status";
import type { CircuitInfo, HomeAssistant } from "./types";
import { followUnit } from "./units";
import { userLocale } from "./time";
import { MAIN_GROUP, circuitGroup, floorGroup, waterSource } from "./water-source";

/** What a thermostat is to the plugin (`vtherm_link.ThermostatRole`). */
export type Role = "room" | "outside" | "parent" | "unknown";
/** A room's window (`websocket_api.WINDOW_STATES`): closed and still warming back, the plugin
 * does not let it count as the room that needs heat most. */
export type WindowState = "open" | "warming_back" | "closed";

const ROLES: readonly Role[] = ["room", "outside", "parent", "unknown"];

export interface ZoneCircuit {
  id: string;
  /** Its name in the settings: its number ("1") where it has none. */
  name: string;
  /** How its water is made (`CircuitInfo["control"]`); absent from an older plugin's answer. */
  control?: CircuitInfo["control"] | null;
  /** The room needs heat most in this circuit; `null` where the plugin cannot tell. */
  critical: boolean | null;
}

/** The `zone` command's answer; `null` where the plugin does not know. */
export interface ZoneAnswer {
  role: Role;
  entity_id: string | null;
  calling: boolean | null;
  /** W9: a valve of the room is held open for the boiler's pump, or being closed by the plugin;
   * absent from an older plugin. */
  held_open?: unknown;
  circuits: ZoneCircuit[];
  critical: boolean | null;
  /** Its setpoint minus its temperature, in kelvin: below 0 above its setpoint. */
  deficit: number | null;
  window: WindowState | null;
  on_purpose: boolean;
  children: string[];
  /** W32 (`websocket_api.room_water_view`): the waters the room is of, by group; absent where
   * everyone in the house shares the main curve, and from an older plugin. Read by `roomWaters`. */
  room_waters?: unknown;
  /** W32: Control state's attributes on whose water the boiler gives; read by `waterSource`. */
  water_source?: unknown;
}

const CHOICES = ["main_curve", "own_curve", "fixed"] as const;

/** A water the room is of. */
export interface RoomWater {
  group: string;
  /** What it follows (`core/water.py`, `WaterChoice`). */
  choice: (typeof CHOICES)[number];
  /** The boiler is given this water apart from its own (the circuit it mixes itself). */
  ownSetpoint: boolean;
  /** It is that of the floor rooms on a circuit with other water. */
  floor: boolean;
  /** The room's circuits that carry it. */
  circuits: ZoneCircuit[];
}

/** The waters the room is of; `null` where the answer does not say, or says what does not fit: a
 * wrong type, a group twice, one of no circuit of the room, a main curve that is not one. */
export function roomWaters(zone: ZoneAnswer): RoomWater[] | null {
  const items = zone.room_waters;
  if (!Array.isArray(items) || items.length === 0) return null;
  const waters: RoomWater[] = [];
  const taken = new Set<ZoneCircuit>();
  for (const item of items as unknown[]) {
    if (typeof item !== "object" || item === null) return null;
    const { group, choice: said, own_setpoint: ownSetpoint } = item as Record<string, unknown>;
    const choice = CHOICES.find((code) => code === said);
    if (typeof group !== "string" || !choice || typeof ownSetpoint !== "boolean") return null;
    if (waters.some((water) => water.group === group)) return null;
    if (group === MAIN_GROUP) {
      if (choice !== "main_curve" || ownSetpoint) return null;
      waters.push({ group, choice, ownSetpoint, floor: false, circuits: [] });
      continue;
    }
    const circuit = zone.circuits.find(({ id }) => group === circuitGroup(id) || group === floorGroup(id));
    if (!circuit) return null;
    const floor = group === floorGroup(circuit.id);
    if (floor && choice === "main_curve") return null; // those are the main curve's rooms
    taken.add(circuit);
    waters.push({ group, choice, ownSetpoint, floor, circuits: [circuit] });
  }
  // The main curve's water is that of the room's other circuits.
  return waters.map((water) =>
    water.group === MAIN_GROUP ? { ...water, circuits: zone.circuits.filter((circuit) => !taken.has(circuit)) } : water,
  );
}

/** Whom the boiler's water is for, seen from the room: its own water, set by a call or held after
 * the last one; others'; nobody's; or the room's water is one the boiler is given apart. */
export type BoilerWater = "calling" | "held" | "other" | "nobody" | "apart";

/** W32: what the answer says of the room and the boiler's water; `null` for what it does not say. */
export function roomWaterNow(
  zone: ZoneAnswer,
  waters: RoomWater[] | null,
): { boiler: BoilerWater | null; noData: boolean } {
  const attributes = zone.water_source;
  const source =
    typeof attributes === "object" && attributes !== null && !Array.isArray(attributes)
      ? waterSource({ attributes: attributes as Record<string, unknown> })
      : null;
  if (!source) return { boiler: null, noData: false };
  // A room whose call the plugin knows is no room without data: the two contradict each other.
  const noData = zone.calling === null && zone.entity_id !== null && source.unknownRooms.includes(zone.entity_id);
  if (!waters) return { boiler: null, noData };
  const names = (water: RoomWater) => source.groups.includes(water.group);
  // The boiler's water is never one it is given apart.
  if (waters.some((water) => water.ownSetpoint && names(water))) return { boiler: null, noData };
  const boiler = waters.every((water) => water.ownSetpoint)
    ? "apart"
    : source.basis === "nobody"
      ? "nobody"
      : waters.some(names)
        ? source.basis
        : "other";
  return { boiler, noData };
}

/** How often the widget asks again: the plugin looks at the rooms every 30 s. */
export const REFRESH_MS = 30_000;
/** How long a thermostat the plugin cannot match stays hidden before the widget asks again: VT
 * may hand it over meanwhile. */
export const UNKNOWN_HIDDEN_MS = 5 * 60_000;
/** How long the widget stays hidden while the plugin is not running before it asks again. */
export const NOT_RUNNING_HIDDEN_MS = 60_000;

type Kept = { zone: ZoneAnswer } | { hiddenUntil: number };

/** What the plugin last answered, by thermostat (its VT config entry). */
const kept = new Map<string, Kept>();

function hide(thermostatId: string, forMs: number): void {
  kept.set(thermostatId, { hiddenUntil: Date.now() + forMs });
}

function remember(thermostatId: string, zone: ZoneAnswer): void {
  if (zone.role === "unknown") hide(thermostatId, UNKNOWN_HIDDEN_MS);
  else kept.set(thermostatId, { zone });
}

function shownFor(thermostatId: string, now = Date.now()): boolean {
  const last = kept.get(thermostatId);
  return !(last !== undefined && "hiddenUntil" in last && now < last.hiddenUntil);
}

/** The `zone` command's answer, with the parts the widget reads; any other is incomplete. */
export function zoneOf(answer: unknown): ZoneAnswer {
  const whole =
    typeof answer === "object" &&
    answer !== null &&
    ROLES.includes((answer as { role?: Role }).role as Role) &&
    Array.isArray((answer as { circuits?: unknown }).circuits) &&
    Array.isArray((answer as { children?: unknown }).children);
  if (!whole) throw new IncompleteAnswer("zone");
  return answer as ZoneAnswer;
}

type Shown =
  | { kind: "loading" }
  | { kind: "hidden" }
  | { kind: "zone"; zone: ZoneAnswer }
  | { kind: "error"; message: string };

function shownOf(thermostatId: string): Shown {
  if (!shownFor(thermostatId)) return { kind: "hidden" };
  const last = kept.get(thermostatId);
  return last !== undefined && "zone" in last ? { kind: "zone", zone: last.zone } : { kind: "loading" };
}

function languageOf(hass: HomeAssistant | undefined): string | undefined {
  return hass ? userLocale(hass) : undefined;
}

export class RoomWidget extends LitElement {
  static properties = {
    thermostatId: { attribute: false },
    narrow: { attribute: false },
    shown: { state: true },
  };

  /** Whether the widget shows for a thermostat: not while the plugin's last answer hides it. */
  static shownFor(thermostatId: string, now = Date.now()): boolean {
    return shownFor(thermostatId, now);
  }

  /** The thermostat's VT config entry, as the dashboard names it. */
  declare thermostatId: string;
  /** The dashboard on a narrow screen, as it says: a phone. */
  declare narrow: boolean;
  declare shown: Shown;
  private current?: HomeAssistant;
  private askedFor?: string;
  private asking = 0;
  private timer?: number;
  private readonly retry = new Reconnect(this, () => this.current?.connection);

  constructor() {
    super();
    this.thermostatId = "";
    this.narrow = false;
    this.shown = { kind: "loading" };
  }

  /** Home Assistant's state: the dashboard hands it at each change. The widget reads only its
   * connection, language and unit from it, so it draws again only when the language changes. */
  get hass(): HomeAssistant | undefined {
    return this.current;
  }

  set hass(hass: HomeAssistant | undefined) {
    const before = this.current;
    this.current = hass;
    followUnit(hass); // Home Assistant's unit, before anything renders (I14.13)
    if (before === undefined || languageOf(before) !== languageOf(hass)) this.requestUpdate();
  }

  connectedCallback(): void {
    super.connectedCallback();
    this.timer = window.setInterval(() => void this.ask(), REFRESH_MS);
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    if (this.timer !== undefined) window.clearInterval(this.timer);
    this.timer = undefined;
  }

  protected willUpdate(changed: PropertyValues<this>): void {
    if (changed.has("thermostatId")) this.shown = shownOf(this.thermostatId);
    if (this.current && this.thermostatId && this.askedFor !== this.thermostatId) {
      this.askedFor = this.thermostatId;
      void this.ask();
    }
  }

  private async ask(): Promise<void> {
    const hass = this.current;
    const thermostatId = this.thermostatId;
    if (!hass || !thermostatId) return;
    this.asking += 1;
    const turn = this.asking;
    const current = () => turn === this.asking && thermostatId === this.thermostatId;
    try {
      const zone = zoneOf(await hass.callWS({ type: `${DOMAIN}/zone`, vt_entry_id: thermostatId }));
      this.retry.done("zone");
      remember(thermostatId, zone);
      if (current()) this.shown = shownOf(thermostatId);
    } catch (err) {
      // A dropped connection: the widget keeps what it shows and asks again once it is back.
      if (this.retry.dropped(err, "zone", () => this.ask())) return;
      if (errorInfo(err).code === "not_running") {
        hide(thermostatId, NOT_RUNNING_HIDDEN_MS);
        if (current()) this.shown = { kind: "hidden" };
      } else if (current()) {
        this.shown = { kind: "error", message: errorText(err, languageOf(hass)) };
      }
    }
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(languageOf(this.current), `dashboard.widget.room.${key}`, values);
  }

  /** A value the plugin does not know: "—", said "unavailable" to a screen reader. */
  private missing(): TemplateResult {
    return html`<span aria-label=${this.t("unavailable")}>—</span>`;
  }

  private yesNo(value: boolean | null): TemplateResult | string {
    return value === null ? this.missing() : this.t(value ? "yes" : "no");
  }

  private line(label: string, value: TemplateResult | string): TemplateResult {
    return html`<div><dt>${label}</dt><dd>${value}</dd></div>`;
  }

  /** W32: the room's water, by circuit where it is of several; whom the boiler's water is for now;
   * and that VT gives nothing for the room. A line the answer does not support is left out. */
  private water(
    zone: ZoneAnswer,
    title: (circuit: ZoneCircuit) => string,
  ): TemplateResult | typeof nothing {
    const waters = roomWaters(zone);
    const { boiler, noData } = roomWaterNow(zone, waters);
    const words = (water: RoomWater) => {
      const text = this.t(`${water.floor ? "floor" : "water"}_${water.choice}`);
      const circuits = (waters ?? []).length > 1 ? water.circuits.map(title).join(", ") : "";
      return circuits ? `${circuits}: ${text}` : text;
    };
    const line = (name: string, value: TemplateResult | string) =>
      html`<div data-line=${name}><dt>${this.t(name)}</dt><dd>${value}</dd></div>`;
    return html`${waters
      ? line("water", html`${waters.map((water) => html`<div class="part">${words(water)}</div>`)}`)
      : nothing}
    ${boiler ? line("boiler_water", this.t(`boiler_water_${boiler}`)) : nothing}
    ${noData ? line("vt_data", this.t("vt_data_none")) : nothing}`;
  }

  private room(zone: ZoneAnswer): TemplateResult {
    const language = languageOf(this.current) ?? "en";
    const deficit = zone.deficit;
    const above = deficit !== null && deficit < 0;
    const t = (key: string, values?: Record<string, string>) => localize(language, key, values);
    const title = (circuit: ZoneCircuit) => circuitTitle(circuit.name, circuit.control, t);
    const circuits = zone.circuits.map(title).join(", ");
    return html`<dl>
      ${this.line(
        this.t("calling"),
        // W9: a valve held open for the pump is no call; a room that calls all the same, calls;
        // with the call not known, no "No" is said.
        zone.held_open === true && zone.calling !== true
          ? this.t(zone.calling === false ? "held_open" : "held_open_only")
          : this.yesNo(zone.calling),
      )}
      ${this.line(this.t("counted"), this.t("yes"))}
      ${this.line(this.t("circuit"), circuits || this.missing())}
      ${this.water(zone, title)}
      ${this.line(this.t("critical"), this.yesNo(zone.critical))}
      ${this.line(
        this.t(above ? "above" : "below"),
        deficit === null ? this.missing() : formatDifference(Math.abs(deficit), language),
      )}
      ${this.line(this.t("window"), zone.window === null ? this.missing() : this.t(`window_${zone.window}`))}
    </dl>`;
  }

  private content(zone: ZoneAnswer): TemplateResult | typeof nothing {
    switch (zone.role) {
      case "room":
        return this.room(zone);
      case "outside":
        return html`<p class="note">${this.t(zone.on_purpose ? "outside_on_purpose" : "outside")}</p>`;
      case "parent":
        return html`<p class="note">${this.t("parent", { names: zone.children.join(", ") || "—" })}</p>`;
    }
    return nothing;
  }

  render() {
    const shown = this.shown;
    if (shown.kind === "hidden") return nothing;
    const title = html`<h3>${this.t("title")}</h3>`;
    const language = languageOf(this.current);
    switch (shown.kind) {
      case "loading":
        return html`${title}<p class="note">${localize(language, "panel.loading")}</p>`;
      case "error":
        return html`${title}
          <p class="note error" role="alert">${localize(language, "panel.error", { message: shown.message })}</p>`;
      case "zone":
        return shown.zone.role === "unknown" ? nothing : html`${title}${this.content(shown.zone)}`;
    }
    return nothing;
  }

  static styles = css`
    :host {
      display: block;
      padding: 16px;
    }
    h3 {
      margin: 0 0 12px;
      font-size: 1rem;
      font-weight: 600;
    }
    dl {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin: 0;
    }
    /* A label and its value on one line: the label wraps, the value keeps its words whole — a
       short one ("Yes") never breaks inside a word beside a long label (T2). */
    dl > div {
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      gap: 12px;
    }
    dt {
      flex: 1 1 auto;
      min-width: 0;
      color: var(--secondary-text-color);
      overflow-wrap: break-word;
    }
    dd {
      flex: 0 1 auto;
      max-width: 60%;
      margin: 0;
      text-align: end;
      overflow-wrap: break-word;
    }
    .note {
      margin: 0;
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color, #db4437);
    }
  `;
}

if (!customElements.get(ROOM_WIDGET_TAG)) {
  customElements.define(ROOM_WIDGET_TAG, RoomWidget);
}
