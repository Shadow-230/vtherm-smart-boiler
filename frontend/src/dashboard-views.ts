// The plugin's views inside the VTherm Dashboard (docs/en/development/plans/
// plan-vtherm-dashboard.md, VD2). They live in the page's module, which the dashboard's module
// imports, so each element is defined once in the browser, behind `customElements.get` as the
// others. The dashboard hands an element `hass` and `narrow` only: a view reads the installation
// itself, as the cards do (`cards.ts`), and draws no card or border of its own — the dashboard
// draws them. A later step adds its view here as a subclass of `DashboardView`.
import { LitElement, css, html, nothing, type TemplateResult } from "lit";
import { OVERVIEW_PAGE_TAG } from "./dashboard/tags";
import { errorInfo, errorText, installationOf } from "./errors";
import { localize } from "./localize";
import "./overview";
import { PARTS } from "./overview";
import "./settings-view"; // the settings: the Configuration menu's entry and the tab's last page (VD6)
import { Reconnect } from "./reconnect";
import { askUntilRunning } from "./refetch";
import type { HomeAssistant, Installation } from "./types";
import { followUnit } from "./units";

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
  private readonly retry = new Reconnect(this, () => this.hass?.connection);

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
      color: var(--error-color);
    }
  `;
}

/** The overview, every part of it, as a page of the plugin's own tab. A save of the curve from it
 * reloads the plugin, as from the page. */
export class DashboardOverview extends DashboardView {
  protected content(installation: Installation) {
    return html`<vtherm-smart-boiler-overview
      .parts=${PARTS}
      .hass=${this.hass}
      .installation=${installation}
      @installation-changed=${() => void this.refetchSoon()}
    ></vtherm-smart-boiler-overview>`;
  }
}

if (!customElements.get(OVERVIEW_PAGE_TAG)) {
  customElements.define(OVERVIEW_PAGE_TAG, DashboardOverview);
}
