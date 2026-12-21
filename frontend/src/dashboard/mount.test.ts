// @vitest-environment happy-dom
// T1 (docs/en/development/plans/plan-u-dashboard-ui.md): every contribution's element mounted as
// the VTherm Dashboard 0.3.1 mounts it — `Object.assign(element, props)` with the whole props of
// its hook —, connected, then set again on a change. F33: two widgets defined a read-only
// `language`, the dashboard's props carry `language`, so the assignment threw and the dashboard
// showed nothing; the SDK's fake host passes neither `language` nor `subpath`, so no test saw it.
import type { ComponentHookName, ConfigErrors, ConfigValues, Contributions, HookProps } from "@vtherm/dashboard-sdk";
import { createFakeHass, type FakeHass } from "@vtherm/dashboard-sdk/testing";
import { afterEach, describe, expect, it } from "vitest";
import "../dashboard-room";
import "../dashboard-views";
import "../dashboard-widgets";
import type { Installation } from "../types";
import { definition } from "./definition";

/** What the dashboard 0.3.1 hands every element beside the SDK's props (plan-u-dashboard-ui.md):
 * the user's language and the part of the address below the element's page. */
interface HostExtras {
  language: string;
  subpath: string;
}

/** Every prop of a hook, none optional: a prop the SDK adds fails the type check until it is
 * passed here too (`npm run build` checks the tests' types). */
type HostProps<H extends ComponentHookName> = Required<HookProps<H>> & HostExtras;

const INSTALLATION = {
  entry_id: "abc",
  title: "Boiler",
  entities: {},
  signals: {},
  boiler: { type: null, dhw: "none", condensing: true },
  circuits: [],
  weather: null,
  page_version: "now",
} as unknown as Installation;

const ALL_WELL = {
  alarms: [],
  unknown: [],
  checks: ["link", "signals", "boiler_fault", "pressure", "control", "verdict"].map((key) => ({
    key,
    state: "ok",
    codes: [],
    value: null,
  })),
};

const ROOM = {
  role: "room",
  entity_id: "climate.room",
  calling: true,
  circuits: [{ id: "main", name: "Radiators", critical: true }],
  critical: true,
  deficit: 1.0,
  window: "closed",
  on_purpose: false,
  children: [],
};

/** The plugin answering what the elements ask; anything else refused, as an older plugin would. */
function answer(message: Readonly<Record<string, unknown>>): unknown {
  switch (message.type) {
    case "vtherm_smart_boiler/installation":
      return INSTALLATION;
    case "vtherm_smart_boiler/alarms":
      return ALL_WELL;
    case "vtherm_smart_boiler/zone":
      return ROOM;
  }
  throw { code: "unknown_command", message: String(message.type) };
}

function hassIn(language: string): FakeHass {
  const hass = createFakeHass({ language });
  hass.setWebSocketHandler(answer);
  return hass;
}

/** The props of each hook as the dashboard passes them; the second round changes every value, as
 * a new `hass`, a narrower window or another draft does. */
function propsOf(round: 0 | 1): { [H in ComponentHookName]: HostProps<H> } {
  const language = round === 0 ? "en" : "pl";
  const base = { hass: hassIn(language), narrow: round === 1, language, subpath: round === 0 ? "" : "more" };
  const values: ConfigValues = round === 0 ? {} : { changed: true };
  const errors: ConfigErrors = round === 0 ? {} : { changed: "invalid" };
  const config = {
    values,
    errors,
    proposeChanges: () => undefined,
    draft: {
      dirty: round === 1,
      saving: false,
      messages: [],
      save: async () => "success" as const,
      discard: () => undefined,
    },
  };
  const thermostatId = round === 0 ? "climate.room" : "climate.other";
  return {
    tab_page: base,
    global_page: base,
    global_widget: { ...base, central: { entryId: "central", values } },
    general_config: { ...base, ...config },
    thermostat_config: { ...base, ...config, thermostatId, centralValues: values },
    thermostat_widget: { ...base, thermostatId },
  };
}

/** Each contribution that draws an element: its hook, its identifier and its element's tag. */
function mounted(contributions: Contributions): { hook: ComponentHookName; id: string; component: string }[] {
  return Object.entries(contributions).flatMap(([hook, entries]) =>
    (entries as readonly { id: string; component?: unknown }[])
      .filter((entry) => typeof entry.component === "string")
      .map((entry) => ({ hook: hook as ComponentHookName, id: entry.id, component: entry.component as string })),
  );
}

async function settle(element: HTMLElement): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
  await (element as HTMLElement & { updateComplete?: Promise<unknown> }).updateComplete;
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

/** The text an element draws, its inner elements' own shadow roots included. */
function drawn(node: Node): string {
  const root = node instanceof Element && node.shadowRoot ? node.shadowRoot : node;
  const own = [...root.childNodes].map((child) => (child.nodeType === Node.TEXT_NODE ? (child.textContent ?? "") : drawn(child)));
  return own.join(" ").trim();
}

const shown: HTMLElement[] = [];
afterEach(() => {
  for (const element of shown.splice(0)) element.remove();
});

const CONTRIBUTIONS = mounted(definition.contributions);

describe("every contribution mounted as the dashboard 0.3.1 mounts it", () => {
  it("covers every hook the plugin draws an element in", () => {
    expect(new Set(CONTRIBUTIONS.map((entry) => entry.hook))).toEqual(
      new Set(["tab_page", "global_widget", "thermostat_widget", "general_config"]),
    );
  });

  it.each(CONTRIBUTIONS.map((entry) => [entry.id, entry] as const))(
    "%s takes the host's whole props, twice, and draws",
    async (_id, { hook, component }) => {
      const element = document.createElement(component);
      expect(customElements.get(component)).toBeDefined();
      // The dashboard sets the props before it connects the element, then again at each change.
      expect(() => Object.assign(element, propsOf(0)[hook])).not.toThrow();
      document.body.append(element);
      shown.push(element);
      await settle(element);
      expect(drawn(element)).not.toBe("");
      expect(() => Object.assign(element, propsOf(1)[hook])).not.toThrow();
      await settle(element);
      expect(drawn(element)).not.toBe("");
    },
  );
});
