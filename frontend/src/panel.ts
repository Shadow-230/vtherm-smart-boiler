// The Boiler page in Home Assistant's sidebar (docs/en/development/plans/plan-i10-boiler-page.md). It reads
// the installation from the plugin once, then follows Home Assistant's states; the overview draws
// what they say. The schematic, the curve and the last 24 h come in the next steps.
import { LitElement, css, html, nothing } from "lit";
import { errorInfo, errorText, installationOf } from "./errors";
import { localize } from "./localize";
import { Reconnect } from "./reconnect";
import { askUntilRunning } from "./refetch";
import "./analyses-view";
import "./burner-view";
import "./cards";
import "./dashboard-room";
import "./dashboard-views";
import "./dashboard-widgets";
import { OVERVIEW_TAG, type SmartBoilerOverview } from "./overview";
import "./journal-view";
import { DEFAULT_RANGE, windowOf, type Range } from "./range";
import { DOMAIN, type Localize } from "./status";
import { homeZone } from "./time";
import "./status-view";
import { followUnit } from "./units";
import "./use-view";
import type { ConnectionEvents, HomeAssistant, Installation, PanelInfo } from "./types";
import { isStale, versionOf } from "./version";

/** This page's own version, from the address Home Assistant loaded it from. */
const OWN_VERSION = versionOf(import.meta.url);

export const PANEL_TAG = "vtherm-smart-boiler-panel";

const TABS = ["overview", "burner", "use", "analyses", "journal", "status"] as const;
type Tab = (typeof TABS)[number];

/** The tab a link names (#burner), else the overview. */
function tabOf(hash: string): Tab {
  const name = hash.replace(/^#/, "");
  return (TABS as readonly string[]).includes(name) ? (name as Tab) : "overview";
}

type Load =
  | { kind: "loading" }
  | { kind: "ready"; installation: Installation }
  | { kind: "not_running" }
  | { kind: "error"; message: string };

export class SmartBoilerPanel extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { type: Boolean },
    panel: { attribute: false },
    load: { state: true },
    tab: { state: true },
    texts: { state: true },
    range: { state: true },
  };

  declare hass?: HomeAssistant;
  declare narrow: boolean;
  declare panel?: PanelInfo;
  declare load: Load;
  declare tab: Tab;
  /** I18.2: the time range the Overview and the Burner tab show, one for both — the last 24 h
   * until another is picked, kept while the page is open. */
  declare range: Range;
  /** The plugin's own texts — its entities' names and states — in the user's language, as Home
   * Assistant hands them out; the tabs that tell what the entities say read them. */
  declare texts: Localize | null;
  private requested = false;
  private textsFor = "";
  private readonly retry = new Reconnect(this, () => this.hass?.connection);
  /** The connection listened to for "ready": back after a drop — a restart of Home Assistant,
   * an update among them — the installation is read again, and with it the version served. */
  private listening?: { connection: ConnectionEvents; listener: () => void };
  /** This page's own version (a test sets another). */
  ownVersion: string | null = OWN_VERSION;

  constructor() {
    super();
    this.narrow = false;
    this.load = { kind: "loading" };
    this.tab = tabOf(location.hash);
    this.texts = null;
    this.range = DEFAULT_RANGE;
  }

  /** I18.2: a view picked another range (its `range-changed` event): both views follow it. */
  pickRange(range: Range): void {
    this.range = range;
  }

  private choose(tab: Tab): void {
    this.tab = tab;
    history.replaceState(history.state, "", tab === "overview" ? location.pathname : `#${tab}`);
  }

  /** I16.2, "Show on the chart" in the journal: the overview, its chart at that moment — back on
   * the last 24 h, where the journal offers it, when the range shown does not hold it (I18.3). */
  async showMoment(at: number): Promise<void> {
    this.choose("overview");
    const { start, end } = windowOf(this.range, Date.now(), homeZone(this.hass));
    if (!(at >= start && at <= end)) this.range = DEFAULT_RANGE;
    await this.updateComplete;
    this.renderRoot.querySelector<SmartBoilerOverview>(OVERVIEW_TAG)?.showMoment(at);
  }

  private t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  protected willUpdate(): void {
    followUnit(this.hass); // I14.13: Home Assistant's unit, before anything renders
    if (this.hass && !this.requested) {
      this.requested = true;
      void this.fetchInstallation();
    }
    const hass = this.hass;
    if (hass?.loadBackendTranslation && this.textsFor !== hass.language) {
      this.textsFor = hass.language;
      hass.loadBackendTranslation("entity", DOMAIN).then(
        (texts) => (this.texts = texts),
        () => (this.texts = null),
      );
    }
  }

  protected updated(): void {
    const connection = this.hass?.connection;
    if (!connection || typeof connection.addEventListener !== "function") return;
    if (this.listening?.connection === connection) return;
    this.stopListening();
    // A read the drop caught is read again by `retry` itself.
    const listener = (): void => {
      if (!this.retry.waiting) void this.fetchInstallation(false);
    };
    connection.addEventListener("ready", listener);
    this.listening = { connection, listener };
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this.stopListening();
  }

  private stopListening(): void {
    this.listening?.connection.removeEventListener?.("ready", this.listening.listener);
    this.listening = undefined;
  }

  private async fetchInstallation(showLoading = true): Promise<void> {
    if (!this.hass) return;
    if (showLoading) this.load = { kind: "loading" };
    try {
      const installation = installationOf<Installation>(
        await this.hass.callWS<Installation>({ type: "vtherm_smart_boiler/installation" }),
      );
      this.retry.done("installation");
      this.load = { kind: "ready", installation };
    } catch (err) {
      // A dropped connection (the app in the background, another network): what the page shows
      // stays, and it asks again once the connection is back.
      if (this.retry.dropped(err, "installation", () => this.fetchInstallation(false))) return;
      this.load =
        errorInfo(err).code === "not_running"
          ? { kind: "not_running" }
          : { kind: "error", message: errorText(err, this.hass?.language) };
    }
  }

  /** After a save from the page the plugin reloads its settings: read the installation again
   * once it runs again — every 2 s for 30 s at most, as a reload can take longer than a fixed
   * wait — keeping the page as it is meanwhile. */
  private async refetchSoon(): Promise<void> {
    const hass = this.hass;
    if (!hass) return;
    await askUntilRunning(
      async () =>
        installationOf<Installation>(await hass.callWS<Installation>({ type: "vtherm_smart_boiler/installation" })),
      { everyMs: 2000, withinMs: 30000, wait: (ms) => new Promise((done) => window.setTimeout(done, ms)) },
    ).then((asked) => {
      if (asked.kind === "ready") {
        this.retry.done("installation");
        this.load = { kind: "ready", installation: asked.value };
      } else if (asked.kind === "not_running") {
        this.retry.done("installation");
        this.load = { kind: "not_running" };
      } else if (!this.retry.dropped(asked.error, "installation", () => this.refetchSoon())) {
        this.load = { kind: "error", message: errorText(asked.error, this.hass?.language) };
      }
    });
  }

  private body() {
    switch (this.load.kind) {
      case "loading":
        return html`<p class="note">${this.t("panel.loading")}</p>`;
      case "not_running":
        return html`<p class="note">${this.t("panel.not_running")}</p>`;
      case "error":
        return html`<p class="note error" role="alert">
          ${this.t("panel.error", { message: this.load.message })}
        </p>`;
      case "ready":
        // The views stay mounted, so each keeps what it read while another is shown.
        return html`<vtherm-smart-boiler-overview
            ?hidden=${this.tab !== "overview"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            .range=${this.range}
            .picker=${true}
            @installation-changed=${() => void this.refetchSoon()}
            @range-changed=${(e: CustomEvent<Range>) => this.pickRange(e.detail)}
          ></vtherm-smart-boiler-overview>
          <vtherm-smart-boiler-burner
            ?hidden=${this.tab !== "burner"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            .range=${this.range}
            @range-changed=${(e: CustomEvent<Range>) => this.pickRange(e.detail)}
          ></vtherm-smart-boiler-burner>
          <vtherm-smart-boiler-use
            ?hidden=${this.tab !== "use"}
            .hass=${this.hass}
            .installation=${this.load.installation}
          ></vtherm-smart-boiler-use>
          <vtherm-smart-boiler-analyses
            ?hidden=${this.tab !== "analyses"}
            .hass=${this.hass}
            .installation=${this.load.installation}
          ></vtherm-smart-boiler-analyses>
          <vtherm-smart-boiler-journal
            ?hidden=${this.tab !== "journal"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            .texts=${this.texts}
            @show-moment=${(e: CustomEvent<number>) => void this.showMoment(e.detail)}
          ></vtherm-smart-boiler-journal>
          <vtherm-smart-boiler-status
            ?hidden=${this.tab !== "status"}
            .hass=${this.hass}
            .installation=${this.load.installation}
            .texts=${this.texts}
          ></vtherm-smart-boiler-status>`;
    }
  }

  render() {
    return html`
      <header class="toolbar">
        ${this.narrow
          ? html`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>`
          : nothing}
        <h1>${this.t("panel.title")}</h1>
      </header>
      <nav class="tabs" aria-label=${this.t("tabs.label")}>
        ${TABS.map(
          (tab) => html`<button
            class="tab ${this.tab === tab ? "on" : ""}"
            aria-current=${this.tab === tab ? "page" : "false"}
            @click=${() => this.choose(tab)}
          >
            ${this.t(`tabs.${tab}`)}
          </button>`,
        )}
      </nav>
      <main>
        ${this.retry.waiting ? html`<p class="note reconnecting">${this.t("panel.reconnecting")}</p>` : nothing}
        ${this.load.kind === "ready" && isStale(this.ownVersion, this.load.installation.page_version)
          ? html`<p class="stale" role="status">
              ${this.t("panel.stale")}
              <button class="reload" @click=${() => location.reload()}>${this.t("panel.reload")}</button>
            </p>`
          : nothing}
        ${this.body()}
      </main>
    `;
  }

  static styles = css`
    :host {
      display: block;
      min-height: 100%;
      background: var(--primary-background-color);
      color: var(--primary-text-color);
      font-family: var(--ha-font-family-body, Roboto, sans-serif);
    }
    .toolbar {
      display: flex;
      align-items: center;
      gap: 8px;
      min-height: var(--header-height, 56px);
      padding: 0 16px;
      box-sizing: border-box;
      background: var(--app-header-background-color, var(--primary-color));
      color: var(--app-header-text-color, var(--text-primary-color, #fff));
    }
    h1 {
      margin: 0;
      font-size: 20px;
      font-weight: 400;
    }
    .tabs {
      display: flex;
      gap: 2px;
      padding: 0 8px;
      overflow-x: auto;
      background: var(--app-header-background-color, var(--primary-color));
    }
    .tab {
      appearance: none;
      border: 0;
      background: none;
      font: inherit;
      font-weight: 500;
      padding: 0 clamp(8px, 2.5vw, 16px);
      height: 44px;
      color: var(--app-header-text-color, var(--text-primary-color, #fff));
      opacity: 0.75;
      border-bottom: 2px solid transparent;
      cursor: pointer;
      white-space: nowrap;
    }
    .tab.on {
      opacity: 1;
      border-bottom-color: var(--app-header-text-color, var(--text-primary-color, #fff));
    }
    .tab:focus-visible {
      outline: 2px solid var(--app-header-text-color, #fff);
      outline-offset: -4px;
    }
    [hidden] {
      display: none !important;
    }
    main {
      max-width: 1240px;
      margin: 0 auto;
      padding: 16px;
    }
    .note {
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color, #db4437);
    }
    .reconnecting {
      margin: 0 0 8px;
      font-size: 14px;
    }
    .stale {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px 12px;
      margin: 0 0 12px;
      padding: 10px 14px;
      border-radius: 10px;
      border: 1px solid var(--warning-color, #ffa600);
      font-size: 14px;
    }
    button.reload {
      appearance: none;
      border: 0;
      border-radius: 10px;
      min-height: 36px;
      padding: 0 14px;
      font: inherit;
      font-weight: 600;
      cursor: pointer;
      color: var(--text-primary-color, #fff);
      background: var(--primary-color, #03a9f4);
    }
    button.reload:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: 2px;
    }
  `;
}

if (!customElements.get(PANEL_TAG)) {
  customElements.define(PANEL_TAG, SmartBoilerPanel);
}
