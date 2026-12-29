// The plugin's views inside the VTherm Dashboard (docs/en/development/plans/
// plan-vd-vtherm-dashboard.md, VD2). They live in the page's module, which the dashboard's module
// imports, so each element is defined once in the browser, behind `customElements.get` as the
// others. The dashboard hands an element its props — `hass`, `narrow`, `language` …, each of which
// it must accept (T1, `dashboard/mount.test.ts`) —; a view reads the installation itself, as the cards do (`cards.ts`), and draws no card or border of its own — the dashboard
// draws them. A later step adds its view here as a subclass of `DashboardView`.
import { LitElement, css, html, nothing, type PropertyValues, type TemplateResult } from "lit";
import type { Section } from "./analyses-sections";
import "./analyses-view";
import "./burner-view";
import {
  ANALYSES_DIAGNOSTICS_PAGE_TAG,
  ANALYSES_ENERGY_PAGE_TAG,
  ANALYSES_PAGE_TAG,
  BURNER_PAGE_TAG,
  JOURNAL_PAGE_TAG,
  OVERVIEW_PAGE_TAG,
  STATUS_PAGE_TAG,
  USE_PAGE_TAG,
} from "./dashboard/tags";
import { errorInfo, errorText, installationOf } from "./errors";
import "./journal-view";
import { localize } from "./localize";
import "./overview";
import { PARTS } from "./overview";
import { DEFAULT_RANGE, sameRange, type Range } from "./range";
import "./settings-view"; // the settings: the Configuration menu's entry and the tab's last page (VD6)
import { Reconnect } from "./reconnect";
import { askUntilRunning } from "./refetch";
import { DOMAIN, type Localize } from "./status";
import "./status-view";
import type { ConnectionEvents, HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";
import "./use-view";
import { isStale, versionOf } from "./version";

type Load =
  | { kind: "loading" }
  | { kind: "ready"; installation: Installation }
  | { kind: "not_running" }
  | { kind: "error"; message: string };

/** A view of the plugin's in the dashboard: the installation read once, again after a save from
 * it, and after a dropped connection; what it shows drawn by `content`. */
export class DashboardView extends LitElement {
  static properties = {
    hass: { attribute: false },
    narrow: { attribute: false },
    load: { state: true },
  };

  declare hass?: HomeAssistant;
  /** The dashboard on a narrow screen, as it says: a phone. */
  declare narrow: boolean;
  declare load: Load;
  private requested = false;
  protected readonly retry = new Reconnect(this, () => this.hass?.connection);

  constructor() {
    super();
    this.narrow = false;
    this.load = { kind: "loading" };
  }

  protected willUpdate(): void {
    followUnit(this.hass); // Home Assistant's unit, before anything renders (I14.13)
    if (this.hass && !this.requested) {
      this.requested = true;
      void this.fetchInstallation();
    }
  }

  private async ask(): Promise<Installation> {
    const hass = this.hass as HomeAssistant;
    return installationOf<Installation>(
      await hass.callWS<Installation>({ type: "vtherm_smart_boiler/installation" }),
    );
  }

  protected async fetchInstallation(): Promise<void> {
    if (!this.hass) return;
    try {
      const installation = await this.ask();
      this.retry.done("installation");
      this.load = { kind: "ready", installation };
    } catch (err) {
      // A dropped connection: the view keeps what it shows and asks again once it is back.
      if (this.retry.dropped(err, "installation", () => this.fetchInstallation())) return;
      this.load =
        errorInfo(err).code === "not_running"
          ? { kind: "not_running" }
          : { kind: "error", message: errorText(err, this.hass?.language) };
    }
  }

  /** After a save from the view the plugin reloads: asked again until it runs, every 2 s for
   * 30 s at most, as the page does. */
  protected async refetchSoon(): Promise<void> {
    if (!this.hass) return;
    const asked = await askUntilRunning(() => this.ask(), {
      everyMs: 2000,
      withinMs: 30000,
      wait: (ms) => new Promise((done) => window.setTimeout(done, ms)),
    });
    if (asked.kind === "ready") {
      this.retry.done("installation");
      this.load = { kind: "ready", installation: asked.value };
    } else if (asked.kind === "not_running") {
      this.retry.done("installation");
      this.load = { kind: "not_running" };
    } else if (!this.retry.dropped(asked.error, "installation", () => this.refetchSoon())) {
      this.load = { kind: "error", message: errorText(asked.error, this.hass?.language) };
    }
  }

  protected t(key: string, values?: Record<string, string>): string {
    return localize(this.hass?.language, key, values);
  }

  /** What the view shows once the installation is read. */
  protected content(_installation: Installation): TemplateResult | typeof nothing {
    return nothing;
  }

  render() {
    const reconnecting = this.retry.waiting ? this.t("panel.reconnecting") : "";
    switch (this.load.kind) {
      case "loading":
        return html`<p class="note">${this.t("panel.loading")}</p>
          ${reconnecting ? html`<p class="note">${reconnecting}</p>` : nothing}`;
      case "not_running":
        return html`<p class="note">${this.t("panel.not_running")}</p>`;
      case "error":
        return html`<p class="note error" role="alert">${this.t("panel.error", { message: this.load.message })}</p>`;
      case "ready":
        return html`${reconnecting ? html`<p class="note">${reconnecting}</p>` : nothing}${this.content(
          this.load.installation,
        )}`;
    }
    return nothing;
  }

  static styles = css`
    :host {
      display: block;
    }
    .note {
      margin: 0;
      padding: 8px 0;
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color, #db4437);
    }
  `;
}

/** The page's module's own version, from the address it was loaded from, as the page reads it
 * (`panel.ts`): the dashboard's pages run in that module. */
const OWN_VERSION = versionOf(import.meta.url);

/** I18.2, as on the page: one time range for the tab's Overview and Burner pages — the last 24 h
 * until another is picked. The dashboard may make a page anew each time it is opened, so the
 * range is kept here, while Home Assistant's page stays open, and each page shown follows it. */
class TabRange extends EventTarget {
  range: Range = DEFAULT_RANGE;

  pick(range: Range): void {
    if (sameRange(range, this.range)) return;
    this.range = range;
    this.dispatchEvent(new Event("change"));
  }
}

export const tabRange = new TabRange();

/** A page of the plugin's own tab (VD4): a view of the Boiler page's, the page's content only, its
 * cards drawn as on the page — the dashboard draws the header and the menu and owns the address,
 * so a page never reads nor writes it. As on the page, it reads the installation again once the connection is back — a
 * restart of Home Assistant, an update among them — and says when the plugin serves a newer page
 * than the one running. */
export class DashboardPage extends DashboardView {
  /** This page's own version (a test sets another). */
  ownVersion: string | null = OWN_VERSION;
  /** "Reload" on that notice: the browser's page loaded again, as on the page (a test sets
   * another). */
  reload: () => void = () => window.location.reload();
  private listening?: { connection: ConnectionEvents; listener: () => void };

  protected updated(changed: PropertyValues<this>): void {
    super.updated(changed);
    const connection = this.hass?.connection;
    if (!connection || typeof connection.addEventListener !== "function") return;
    if (this.listening?.connection === connection) return;
    this.stopListening();
    // A read the drop caught is read again by `retry` itself.
    const listener = (): void => {
      if (!this.retry.waiting) void this.fetchInstallation();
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

  render() {
    const stale = this.load.kind === "ready" && isStale(this.ownVersion, this.load.installation.page_version);
    return html`${stale
      ? html`<p class="stale" role="status">
          ${this.t("panel.stale")}
          <button class="reload" @click=${() => this.reload()}>${this.t("panel.reload")}</button>
        </p>`
      : nothing}${super.render()}`;
  }

  static styles = css`
    ${DashboardView.styles}
    /* The dashboard gives a plugin's page the bare content area, while its own pages pad
       themselves 16 px from its menu and the screen's edges (its Configuration pages): the same
       gutter on every page of the tab, as on its last, the settings (settings-view.ts), so the
       content does not shift from one page to the next (the owner, 2026-12-07). A widget, which
       the dashboard draws in a box of its own, has none (DashboardView). */
    :host {
      padding: 16px;
      box-sizing: border-box;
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

/** A page that shows the tab's time range — the Overview and the Burner page —, picked on it. */
class RangedPage extends DashboardPage {
  static properties = { ...DashboardPage.properties, range: { state: true } };

  declare range: Range;
  private readonly follow = (): void => {
    this.range = tabRange.range;
  };

  constructor() {
    super();
    this.range = tabRange.range;
  }

  connectedCallback(): void {
    super.connectedCallback();
    tabRange.addEventListener("change", this.follow);
    this.follow();
  }

  disconnectedCallback(): void {
    super.disconnectedCallback();
    tabRange.removeEventListener("change", this.follow);
  }

  /** A range picked on the page (its view's `range-changed`): the tab's, for both pages. */
  protected pick(range: Range): void {
    tabRange.pick(range);
  }
}

/** The Burner tab, its range picked at its top. */
export class DashboardBurner extends RangedPage {
  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-burner
      .hass=${this.hass}
      .installation=${installation}
      .range=${this.range}
      @range-changed=${(e: CustomEvent<Range>) => this.pick(e.detail)}
    ></vtherm-smart-boiler-burner>`;
  }
}

/** The Use tab. */
export class DashboardUse extends DashboardPage {
  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-use .hass=${this.hass} .installation=${installation}></vtherm-smart-boiler-use>`;
  }
}

/** A sub-tab of the Analyses tab, a page of its own: the dashboard's menu names each of the three
 * under its subject, so the row of sub-tabs is not drawn here. This one is the burner's activity. */
export class DashboardAnalyses extends DashboardPage {
  protected get only(): Section {
    return "burner";
  }

  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-analyses
      .hass=${this.hass}
      .installation=${installation}
      .only=${this.only}
    ></vtherm-smart-boiler-analyses>`;
  }
}

/** The energy signature. */
export class DashboardAnalysesEnergy extends DashboardAnalyses {
  protected get only(): Section {
    return "energy";
  }
}

/** The boiler and its interface. */
export class DashboardAnalysesDiagnostics extends DashboardAnalyses {
  protected get only(): Section {
    return "diagnostics";
  }
}

/** A page whose view tells what the plugin's entities say: the plugin's own texts in the user's
 * language, as the page hands them over. */
class TextsPage extends DashboardPage {
  static properties = { ...DashboardPage.properties, texts: { state: true } };

  declare texts: Localize | null;
  private textsFor = "";

  constructor() {
    super();
    this.texts = null;
  }

  protected willUpdate(): void {
    super.willUpdate();
    const hass = this.hass;
    if (hass?.loadBackendTranslation && this.textsFor !== hass.language) {
      this.textsFor = hass.language;
      hass.loadBackendTranslation("entity", DOMAIN).then(
        (texts) => (this.texts = texts),
        () => (this.texts = null),
      );
    }
  }
}

/** The Journal tab — without "Show on the chart", as the page alone can switch to its overview. */
export class DashboardJournal extends TextsPage {
  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-journal
      .hass=${this.hass}
      .installation=${installation}
      .texts=${this.texts}
      .chart=${false}
    ></vtherm-smart-boiler-journal>`;
  }
}

/** The Status and alarms tab: an administrator forgets a building value there, after confirming,
 * as on the page. */
export class DashboardStatus extends TextsPage {
  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-status
      .hass=${this.hass}
      .installation=${installation}
      .texts=${this.texts}
    ></vtherm-smart-boiler-status>`;
  }
}

for (const [tag, page] of [
  [BURNER_PAGE_TAG, DashboardBurner],
  [USE_PAGE_TAG, DashboardUse],
  [ANALYSES_PAGE_TAG, DashboardAnalyses],
  [ANALYSES_ENERGY_PAGE_TAG, DashboardAnalysesEnergy],
  [ANALYSES_DIAGNOSTICS_PAGE_TAG, DashboardAnalysesDiagnostics],
  [JOURNAL_PAGE_TAG, DashboardJournal],
  [STATUS_PAGE_TAG, DashboardStatus],
] as const) {
  if (!customElements.get(tag)) customElements.define(tag, page);
}

/** The overview, every part of it, as a page of the plugin's own tab: the page's time range
 * picked just above its modulation and chart (I18.3). A save of the curve from it reloads the
 * plugin, as from the page. */
export class DashboardOverview extends RangedPage {
  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-overview
      .parts=${PARTS}
      .hass=${this.hass}
      .installation=${installation}
      .range=${this.range}
      .picker=${true}
      @installation-changed=${() => void this.refetchSoon()}
      @range-changed=${(e: CustomEvent<Range>) => this.pick(e.detail)}
    ></vtherm-smart-boiler-overview>`;
  }
}

if (!customElements.get(OVERVIEW_PAGE_TAG)) {
  customElements.define(OVERVIEW_PAGE_TAG, DashboardOverview);
}
