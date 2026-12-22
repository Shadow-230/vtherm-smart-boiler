// The page itself, without a browser: Lit's server build stands in for the DOM, so the page is
// built and its fetches run, and what it would draw is read from its templates.
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import type { HomeAssistant, Installation } from "./types";

const LOST = { type: "result", success: false, error: { code: 3, message: "Connection lost" } };
const INSTALLATION = {
  entry_id: "abc",
  entities: {},
  signals: {},
  boiler: { type: null, dhw: "none", condensing: true },
  circuits: [],
} as unknown as Installation;

interface Template {
  strings: readonly string[];
  values: readonly unknown[];
}

/** The text and markup a template would draw: its parts and the texts and templates in it. */
function drawn(value: unknown): string {
  if (Array.isArray(value)) return value.map(drawn).join("");
  if (typeof value === "string" || typeof value === "number") return String(value);
  const template = value as Template | null;
  if (template && Array.isArray(template.strings) && Array.isArray(template.values)) {
    return template.strings.map((part, i) => part + (i < template.values.length ? drawn(template.values[i]) : "")).join("");
  }
  return "";
}

function link() {
  const listeners: Array<() => void> = [];
  return {
    listeners,
    addEventListener: (_event: "ready", listener: () => void) => void listeners.push(listener),
    removeEventListener: (_event: "ready", listener: () => void) => {
      const at = listeners.indexOf(listener);
      if (at >= 0) listeners.splice(at, 1);
    },
    ready: () => listeners.slice().forEach((listener) => listener()),
  };
}

function hassWith(answers: unknown[], connection = link()) {
  const asked: string[] = [];
  const hass = {
    language: "pl",
    states: {},
    connection,
    callWS: async (message: Record<string, unknown>) => {
      asked.push(String(message.type));
      const answer = answers.shift();
      if (answer instanceof Rejection) throw answer.error;
      return answer;
    },
    callService: async () => undefined,
  } as unknown as HomeAssistant;
  return { hass, asked, connection };
}

class Rejection {
  constructor(readonly error: unknown) {}
}

async function flush(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

type PanelUnderTest = {
  hass?: HomeAssistant;
  load: { kind: string };
  range: unknown;
  pickRange(range: unknown): void;
  ownVersion: string | null;
  render(): unknown;
  updated(): void;
  disconnectedCallback(): void;
  fetchInstallation(showLoading?: boolean): Promise<void>;
};

type BurnerUnderTest = {
  hass?: HomeAssistant;
  installation?: Installation;
  answer: unknown;
  error: string;
  render(): unknown;
  fetchBurns(): Promise<void>;
};

let Panel: new () => PanelUnderTest;
let Burner: new () => BurnerUnderTest;

beforeAll(async () => {
  // The page reads the browser's address and lists its cards on `window`; Lit's server build
  // needs `document` left undefined.
  vi.stubGlobal("location", { hash: "#status", pathname: "/smart-boiler" });
  vi.stubGlobal("window", globalThis);
  Panel = (await import("./panel")).SmartBoilerPanel as unknown as new () => PanelUnderTest;
  Burner = (await import("./burner-view")).SmartBoilerBurner as unknown as new () => BurnerUnderTest;
});

afterAll(() => void vi.unstubAllGlobals());

describe("the page when the connection drops", () => {
  it("waits for the connection instead of showing an error, then shows the installation", async () => {
    const { hass, asked, connection } = hassWith([new Rejection(LOST), INSTALLATION]);
    const panel = new Panel();
    panel.hass = hass;
    await panel.fetchInstallation(); // what the page does as Home Assistant hands it `hass`
    expect(panel.load.kind).toBe("loading");
    const waiting = drawn(panel.render());
    expect(waiting).not.toContain('role="alert"');
    expect(waiting).not.toContain("[object Object]");
    expect(waiting).toContain("Ponowne łączenie z Home Assistant…");
    connection.ready();
    await flush();
    expect(asked).toEqual(["vtherm_smart_boiler/installation", "vtherm_smart_boiler/installation"]);
    expect(panel.load).toEqual({ kind: "ready", installation: INSTALLATION });
    const ready = drawn(panel.render());
    expect(ready).toContain("<vtherm-smart-boiler-status");
    expect(ready).not.toContain("Ponowne łączenie");
    expect(ready).not.toContain('role="alert"');
  });

  it("takes the older library's bare code for a dropped connection too", async () => {
    const { hass, connection } = hassWith([new Rejection(3), INSTALLATION]);
    const panel = new Panel();
    panel.hass = hass;
    await panel.fetchInstallation();
    expect(drawn(panel.render())).not.toContain('role="alert"');
    connection.ready();
    await flush();
    expect(panel.load.kind).toBe("ready");
  });

  it("still shows a real error, with its message", async () => {
    const { hass, asked, connection } = hassWith([new Rejection({ code: "unknown_error", message: "Boom" })]);
    const panel = new Panel();
    panel.hass = hass;
    await panel.fetchInstallation();
    expect(panel.load).toEqual({ kind: "error", message: "Boom" });
    const shown = drawn(panel.render());
    expect(shown).toContain('role="alert"');
    expect(shown).toContain("Strona nie mogła odczytać danych Smart Boiler: Boom");
    expect(shown).not.toContain("Ponowne łączenie");
    connection.ready();
    await flush();
    expect(asked).toHaveLength(1); // nothing is asked again
  });

  it("names an error without a message in its own words", async () => {
    const { hass } = hassWith([new Rejection({ type: "result", success: false })]);
    const panel = new Panel();
    panel.hass = hass;
    await panel.fetchInstallation();
    expect(drawn(panel.render())).toContain("Strona nie mogła odczytać danych Smart Boiler: brak szczegółów");
  });

  it("still tells that the plugin does not run", async () => {
    const { hass } = hassWith([new Rejection({ code: "not_running", message: "Smart Boiler is not running" })]);
    const panel = new Panel();
    panel.hass = hass;
    await panel.fetchInstallation();
    expect(panel.load.kind).toBe("not_running");
  });
});

/** What a template binds, by the binding's name (".range", "@range-changed"), in every template
 * inside it, in order. */
function bindings(value: unknown, name: string): unknown[] {
  if (Array.isArray(value)) return value.flatMap((item) => bindings(item, name));
  const template = value as Template | null;
  if (!template || !Array.isArray(template.strings) || !Array.isArray(template.values)) return [];
  return template.values.flatMap((bound, i) => [
    ...(template.strings[i].trimEnd().endsWith(`${name}=`) ? [bound] : []),
    ...bindings(bound, name),
  ]);
}

describe("the page's time range", () => {
  it("is the last 24 h until another is picked, one for the overview and the burner tab", async () => {
    const { hass } = hassWith([INSTALLATION]);
    const panel = new Panel();
    panel.hass = hass;
    await panel.fetchInstallation();
    expect(panel.range).toEqual({ kind: "preset", preset: "last_24h" });
    expect(bindings(panel.render(), ".range")).toEqual([panel.range, panel.range]);
    // The burner tab picks yesterday: both views follow.
    const [, burnerPicks] = bindings(panel.render(), "@range-changed") as Array<(e: { detail: unknown }) => void>;
    const yesterday = { kind: "preset", preset: "yesterday" };
    burnerPicks({ detail: yesterday });
    expect(panel.range).toEqual(yesterday);
    expect(bindings(panel.render(), ".range")).toEqual([yesterday, yesterday]);
    const days = { kind: "days", from: "2026-12-01", to: "2026-12-03" };
    panel.pickRange(days as never);
    expect(bindings(panel.render(), ".range")).toEqual([days, days]);
  });
});

// W38-D1: only the widget "The last 24 h" puts the modulation below the timeline, and only it is
// plain. The plugin's own page mounts the overview as it always did: its whole set of parts,
// the modulation above the day's charts, under the range picker, a box of its own for each.
describe("the overview the page mounts (W38)", () => {
  it("has no modulation-below and no plain, and sets no parts: the default, every part", async () => {
    const { hass } = hassWith([INSTALLATION]);
    const panel = new Panel();
    panel.hass = hass;
    await panel.fetchInstallation();
    const markup = drawn(panel.render());
    expect(markup).toContain("<vtherm-smart-boiler-overview");
    for (const name of ["modulation-below", "modulationBelow", "plain", ".parts"]) {
      expect(markup, name).not.toContain(name);
    }
    // The overview's own bindings: the picker is on, the range one for the page.
    expect(bindings(panel.render(), ".picker")).toEqual([true]);
    expect(bindings(panel.render(), "?modulation-below")).toEqual([]);
    expect(bindings(panel.render(), ".modulationBelow")).toEqual([]);
    expect(bindings(panel.render(), "?plain")).toEqual([]);
    expect(bindings(panel.render(), ".plain")).toEqual([]);
  });

  it("is the same after a signal is picked or broken: the page never sets the option", async () => {
    for (const modulation of ["sensor.modulation", "", "   ", 5, null]) {
      const installation = { ...INSTALLATION, signals: { modulation } } as unknown as Installation;
      const { hass } = hassWith([installation]);
      const panel = new Panel();
      panel.hass = hass;
      await panel.fetchInstallation();
      const markup = drawn(panel.render());
      expect(markup, String(modulation)).toContain("<vtherm-smart-boiler-overview");
      expect(markup, String(modulation)).not.toContain("modulation-below");
      expect(markup, String(modulation)).not.toContain("plain");
    }
  });
});

describe("the page left open over an update", () => {
  it("reads the installation again when the connection is back, and says to reload a page the plugin no longer serves", async () => {
    const served = { ...INSTALLATION, page_version: "new" } as Installation;
    const { hass, asked, connection } = hassWith([{ ...INSTALLATION, page_version: "old" }, served]);
    const panel = new Panel();
    panel.ownVersion = "old";
    panel.hass = hass;
    await panel.fetchInstallation();
    panel.updated(); // what Lit does after each render: it listens to the connection once
    panel.updated();
    expect(connection.listeners).toHaveLength(1);
    expect(drawn(panel.render())).not.toContain("stara wersja");
    connection.ready(); // Home Assistant restarted after the update, the connection back
    await flush();
    expect(asked).toEqual(["vtherm_smart_boiler/installation", "vtherm_smart_boiler/installation"]);
    const shown = drawn(panel.render());
    expect(shown).toContain("Smart Boiler został zaktualizowany: ta strona to jeszcze stara wersja.");
    expect(shown).toContain("Odśwież");
    panel.disconnectedCallback();
    expect(connection.listeners).toHaveLength(0);
  });

  it("says nothing where the version is not known, as from an older plugin", async () => {
    const { hass } = hassWith([INSTALLATION]);
    const panel = new Panel();
    panel.ownVersion = "old";
    panel.hass = hass;
    await panel.fetchInstallation();
    expect(drawn(panel.render())).not.toContain("stara wersja");
  });
});

describe("a tab when the connection drops", () => {
  const ANALYSED = { at: null, burns: [] };
  const LATER = { at: null, burns: [{ start: 1, end: 2, kind: "ch", start_seen: true, end_seen: true }] };
  const BURNER_INSTALLATION = { entities: {}, short_burn_min: 10 } as unknown as Installation;

  it("keeps the burns it shows and reads them again once the connection is back", async () => {
    const { hass, connection } = hassWith([ANALYSED, new Rejection(LOST), LATER]);
    const burner = new Burner();
    burner.hass = hass;
    burner.installation = BURNER_INSTALLATION;
    await burner.fetchBurns(); // the first read
    await burner.fetchBurns(); // the refresh 5 minutes later, as the phone switches networks
    expect(burner.answer).toEqual(ANALYSED);
    expect(burner.error).toBe("");
    const waiting = drawn(burner.render());
    expect(waiting).toContain("Monitor nie przeanalizował jeszcze paleń.");
    expect(waiting).toContain("Ponowne łączenie z Home Assistant…");
    expect(waiting).not.toContain('role="alert"');
    connection.ready();
    await flush();
    expect(burner.answer).toEqual(LATER);
    expect(drawn(burner.render())).not.toContain("Ponowne łączenie");
  });

  it("still shows a real error, with its message", async () => {
    const { hass } = hassWith([new Rejection({ code: "unknown_error", message: "Boom" })]);
    const burner = new Burner();
    burner.hass = hass;
    burner.installation = BURNER_INSTALLATION;
    await burner.fetchBurns();
    expect(burner.error).toBe("Nie udało się odczytać paleń: Boom");
    expect(drawn(burner.render())).toContain('role="alert"');
  });
});
