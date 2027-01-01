// @vitest-environment happy-dom
// The thermostat widget "This room and the boiler" in the SDK's fake dashboard (docs/en/development/
// plans/plan-vd-vtherm-dashboard.md, VD5): drawn with only what the dashboard gives — `hass`, `narrow`
// and the thermostat's config entry —, it asks the plugin's `zone` command for the room.
import { createFakeHost, type FakeHost } from "@vtherm/dashboard-sdk/testing";
import type { PlacedEntry } from "@vtherm/dashboard-sdk";
import { describe, expect, it, vi } from "vitest";
import {
  NOT_RUNNING_HIDDEN_MS,
  REFRESH_MS,
  RoomWidget,
  UNKNOWN_HIDDEN_MS,
  type ZoneAnswer,
} from "./dashboard-room";
import { definition } from "./dashboard/definition";
import { NATIVE_IDS, NATIVE_PLUGINS } from "./dashboard/fake-natives";
import { ROOM_WIDGET_ID } from "./dashboard/room";
import { PLUGIN_ID, ROOM_WIDGET_TAG } from "./dashboard/tags";

const ROOM: ZoneAnswer = {
  role: "room",
  entity_id: "climate.living",
  calling: true,
  circuits: [{ id: "main", name: "Radiators", critical: true }],
  critical: true,
  deficit: 1.0,
  window: "closed",
  on_purpose: false,
  children: [],
};

let next = 0;
/** A thermostat's config entry of its own for each test: the widget keeps its last answer by
 * thermostat, as a dashboard that draws a widget anew needs. */
function thermostat(): string {
  next += 1;
  return `vt-entry-${next}`;
}

async function settle(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

/** The plugin registered after the dashboard's own plugins, as the dashboard loads them, so the
 * Overview widgets' placements (VD3) find their targets. */
function registered(): FakeHost {
  const host = createFakeHost({ dashboardVersion: "0.3.0", knownPlugins: [...NATIVE_IDS, PLUGIN_ID] });
  for (const native of NATIVE_PLUGINS) host.registerPlugin(native);
  host.registerPlugin(definition);
  return host;
}

function ours(host: FakeHost): PlacedEntry {
  const entry = host.resolved("thermostat_widget").find((found) => found.id === ROOM_WIDGET_ID);
  expect(entry).toBeDefined();
  return entry as PlacedEntry;
}

function context(host: FakeHost, thermostatId: string) {
  return { hass: host.hass, thermostatId, thermostatType: "over_valve" as const, values: {}, centralValues: {} };
}

type Answer = (message: Readonly<Record<string, unknown>>) => unknown;

/** The widget as the dashboard shows it on a thermostat's overview, the plugin answering with
 * `answer`. */
async function shown(answer: Answer, options: { language?: string; thermostatId?: string } = {}) {
  const host = registered();
  host.hass.setLanguage(options.language ?? "en");
  const asked: Readonly<Record<string, unknown>>[] = [];
  host.hass.setWebSocketHandler((message) => {
    asked.push(message);
    return answer(message);
  });
  const thermostatId = options.thermostatId ?? thermostat();
  const element = (await host.render<"thermostat_widget">(ours(host), { thermostatId })) as RoomWidget;
  await settle();
  await element.updateComplete;
  return { host, element, asked, thermostatId, root: element.shadowRoot as ShadowRoot };
}

function text(root: ShadowRoot): string {
  return (root.textContent ?? "").replace(/\s+/g, " ").trim();
}

/** Each line of the room as label → value. */
function lines(root: ShadowRoot): Record<string, string> {
  const found: Record<string, string> = {};
  for (const row of root.querySelectorAll("dl > div")) {
    const label = row.querySelector("dt")?.textContent?.trim() ?? "";
    found[label] = (row.querySelector("dd")?.textContent ?? "").replace(/\s+/g, " ").trim();
  }
  return found;
}

describe("the thermostat widget's contribution", () => {
  it("goes on every thermostat's overview, one column by two rows, with no issue", () => {
    const host = registered();
    expect(host.issues()).toEqual([]);
    const entry = ours(host);
    expect(entry.contribution).toMatchObject({ component: ROOM_WIDGET_TAG });
    expect(entry.size).toEqual({ columns: 1, rows: 2 });
    expect(host.visible([entry], context(host, thermostat()))).toHaveLength(1);
  });

  it("is defined by the page's module, once", () => {
    expect(customElements.get(ROOM_WIDGET_TAG)).toBe(RoomWidget);
  });
});

describe("the thermostat widget", () => {
  it("asks the plugin for the room by the thermostat's config entry, and shows it", async () => {
    const { asked, root, thermostatId } = await shown(() => ROOM);
    expect(asked).toEqual([{ type: "vtherm_smart_boiler/zone", vt_entry_id: thermostatId }]);
    expect(root.querySelector("h3")?.textContent).toBe("This room and the boiler");
    expect(lines(root)).toEqual({
      "Calls for heat now": "Yes",
      "Counted by VT's central boiler": "Yes",
      Circuit: "Radiators",
      "Needs heat most in its circuit": "Yes",
      "Below its setpoint by": "1.0 °C",
      Window: "Closed",
    });
    expect(root.querySelector("ha-card")).toBeNull(); // the dashboard draws the card
  });

  it("tells a room that does not need heat most, above its setpoint, its window open", async () => {
    const room = { ...ROOM, calling: false, critical: false, deficit: -0.4, window: "open" as const };
    const { root } = await shown(() => room);
    expect(lines(root)).toMatchObject({
      "Calls for heat now": "No",
      "Needs heat most in its circuit": "No",
      "Above its setpoint by": "0.4 °C",
      Window: "Open",
    });
  });

  it("tells a valve held open for the boiler's pump in place of the call, in English and Polish (W9)", async () => {
    const held = { ...ROOM, calling: false, critical: false, held_open: true };
    const { root } = await shown(() => held);
    expect(lines(root)["Calls for heat now"]).toBe("No, held open for the pump");
    expect(lines(root)).toMatchObject({ Circuit: "Radiators", Window: "Closed" }); // the rest as ever
    const polish = await shown(() => held, { language: "pl" });
    expect(lines(polish.root)["Woła o ciepło teraz"]).toBe("Nie, zawór otwarty dla pompy");
  });

  it("says 'Yes' for a room that calls, whatever another valve of it does (W9)", async () => {
    const { root } = await shown(() => ({ ...ROOM, calling: true, held_open: true }));
    expect(lines(root)["Calls for heat now"]).toBe("Yes");
    expect(text(root)).not.toMatch(/held open/i);
  });

  it("says only that the valve is held open where the call is not known, never 'No' (W9)", async () => {
    for (const calling of [null, undefined]) {
      const answer = { ...ROOM, calling, held_open: true };
      const { root } = await shown(() => answer);
      expect(lines(root)["Calls for heat now"], String(calling)).toBe("held open for the pump");
      const polish = await shown(() => answer, { language: "pl" });
      expect(lines(polish.root)["Woła o ciepło teraz"], String(calling)).toBe("zawór otwarty dla pompy");
    }
  });

  it("says nothing of a held valve where the answer does not say so plainly (W9): false, missing, no yes or no", async () => {
    for (const value of [false, undefined, null, "true", "on", 1, [], {}, ["climate.living"]]) {
      const quiet = await shown(() => ({ ...ROOM, calling: false, held_open: value }));
      expect(lines(quiet.root)["Calls for heat now"], JSON.stringify(value)).toBe("No");
      const unknown = await shown(() => ({ ...ROOM, calling: null, held_open: value }));
      expect(lines(unknown.root)["Calls for heat now"], JSON.stringify(value)).toBe("—");
    }
    const { held_open: _none, ...older } = { ...ROOM, calling: false, held_open: false }; // an older plugin
    const { root } = await shown(() => older);
    expect(lines(root)["Calls for heat now"]).toBe("No");
    expect(text(root)).not.toMatch(/held open|undefined|\[object/i);
  });

  it("tells a room outside VT's central boiler nothing of a held valve, whatever the answer carries (W9)", async () => {
    const outside = { ...ROOM, role: "outside" as const, calling: null, circuits: [], critical: null, held_open: true };
    const { root } = await shown(() => outside);
    expect(root.querySelector("dl")).toBeNull();
    expect(text(root)).not.toMatch(/held open/i);
  });

  it("tells a room warming back after its window closed, on two circuits", async () => {
    const circuits = [
      { id: "a", name: "Radiators", critical: false },
      { id: "b", name: "Floor", critical: true },
    ];
    const { root } = await shown(() => ({ ...ROOM, circuits, window: "warming_back" }));
    expect(lines(root)).toMatchObject({ Circuit: "Radiators, Floor", Window: "Closed, the room warming back" });
  });

  it("names a circuit without a name of its own by its number and what it is, as the settings do (U2)", async () => {
    const circuits = [
      { id: "main", name: "1", control: "unmixed_shared", critical: true },
      { id: "c2", name: "2", control: "through_boiler", critical: false },
    ];
    const { root } = await shown(() => ({ ...ROOM, circuits }));
    expect(lines(root).Circuit).toBe("Circuit 1 · straight from the boiler, Circuit 2 · mixed by the boiler");
    const polish = await shown(() => ({ ...ROOM, circuits: [{ id: "main", name: "1", critical: true }] }), { language: "pl" });
    expect(lines(polish.root).Obieg).toBe("Obieg 1"); // an older answer, without how it is fed
  });

  it("keeps each value whole: a short one never breaks inside a word, beside a long label", async () => {
    const css = String(RoomWidget.styles);
    expect(css).toMatch(/dd \{[^}]*overflow-wrap: break-word/);
    expect(css).not.toMatch(/dd \{[^}]*overflow-wrap: anywhere/);
    expect(css).toMatch(/dt \{[^}]*min-width: 0/);
  });

  it("shows a dash for what the plugin does not know, never 0, and says it is unavailable", async () => {
    const unknown = { ...ROOM, calling: null, circuits: [], critical: null, deficit: null, window: null };
    const { root } = await shown(() => unknown);
    expect(lines(root)).toEqual({
      "Calls for heat now": "—",
      "Counted by VT's central boiler": "Yes",
      Circuit: "—",
      "Needs heat most in its circuit": "—",
      "Below its setpoint by": "—",
      Window: "—",
    });
    const dashes = root.querySelectorAll('dd [aria-label="unavailable"]');
    expect(dashes).toHaveLength(5);
  });

  it("says in one grey line that a room outside VT's central boiler does not call it, and where to change that", async () => {
    const outside = { ...ROOM, role: "outside" as const, calling: null, circuits: [], critical: null };
    const { root } = await shown(() => outside);
    expect(root.querySelector("dl")).toBeNull();
    const line = root.querySelectorAll("p.note");
    expect(line).toHaveLength(1);
    expect(line[0].textContent).toContain("does not call the boiler");
    expect(line[0].textContent).toContain("“Used by central boiler”");
    expect(line[0].textContent).toContain("Versatile Thermostat");
    expect(line[0].getAttribute("role")).toBeNull(); // information, not an alarm
  });

  it("names VT's setting in Polish, and as the dashboard shows it, in English", async () => {
    const { root } = await shown(() => ({ ...ROOM, role: "outside" }), { language: "pl" });
    expect(root.querySelector("h3")?.textContent).toBe("Ten pokój i kocioł");
    const line = root.querySelector("p.note")?.textContent ?? "";
    expect(line).toContain("„Używane przez kocioł centralny”");
    expect(line).toContain("Used by central boiler");
  });

  it("does not tell a room left outside on purpose to be ticked in VT", async () => {
    const { root } = await shown(() => ({ ...ROOM, role: "outside", on_purpose: true }));
    expect(text(root)).toContain("left outside the boiler on purpose");
    expect(text(root)).not.toContain("Used by central boiler");
  });

  it("tells a parent that the thermostats it drives call for its room", async () => {
    const parent = { ...ROOM, role: "parent" as const, children: ["Living floor", "Living radiator"] };
    const { root } = await shown(() => parent);
    expect(root.querySelector("dl")).toBeNull();
    expect(text(root)).toContain("(Living floor, Living radiator)");
    expect(text(root)).not.toContain("Used by central boiler");
  });

  it("is hidden for an entry the plugin cannot match, and asks again only later", async () => {
    const { host, root, thermostatId } = await shown(() => ({ ...ROOM, role: "unknown", entity_id: null }));
    expect(text(root)).toBe("");
    expect(RoomWidget.shownFor(thermostatId)).toBe(false);
    expect(host.visible([ours(host)], context(host, thermostatId))).toEqual([]);
    expect(RoomWidget.shownFor(thermostatId, Date.now() + UNKNOWN_HIDDEN_MS + 1)).toBe(true);
  });

  it("is hidden while the plugin is not running", async () => {
    const { host, root, thermostatId } = await shown(() => {
      throw { code: "not_running", message: "Smart Boiler is not running" };
    });
    expect(text(root)).toBe("");
    expect(host.visible([ours(host)], context(host, thermostatId))).toEqual([]);
    expect(RoomWidget.shownFor(thermostatId, Date.now() + NOT_RUNNING_HIDDEN_MS + 1)).toBe(true);
  });

  it("shows the room again once the plugin answers", async () => {
    let running = false;
    const { element, root, thermostatId } = await shown(() => {
      if (!running) throw { code: "not_running" };
      return ROOM;
    });
    expect(RoomWidget.shownFor(thermostatId)).toBe(false);
    running = true;
    element.thermostatId = "another entry";
    await element.updateComplete;
    element.thermostatId = thermostatId;
    await element.updateComplete;
    await settle();
    await element.updateComplete;
    expect(RoomWidget.shownFor(thermostatId)).toBe(true);
    expect(lines(root).Circuit).toBe("Radiators");
  });

  it("tells an error as one, in its own words", async () => {
    const { root } = await shown(() => {
      throw { code: "unknown_error", message: "boom" };
    });
    const alert = root.querySelector('[role="alert"]');
    expect(alert?.textContent).toContain("boom");
    expect(text(root)).not.toContain("[object Object]");
  });

  it("tells an incomplete answer in its own words", async () => {
    const { root } = await shown(() => ({ role: "room" }));
    expect(root.querySelector('[role="alert"]')?.textContent).toContain("the answer is incomplete");
  });

  it("asks once however often the dashboard hands it a new hass, and again on its own clock", async () => {
    const ticks: (() => void)[] = [];
    const clock = vi.spyOn(window, "setInterval").mockImplementation(((tick: () => void, ms: number) => {
      if (ms === REFRESH_MS) ticks.push(tick);
      return ticks.length;
    }) as unknown as typeof window.setInterval);
    try {
      const { element, asked } = await shown(() => ROOM);
      for (let i = 0; i < 5; i += 1) {
        element.hass = { ...(element.hass as object) } as typeof element.hass;
        await element.updateComplete;
      }
      await settle();
      expect(asked).toHaveLength(1);
      expect(ticks).toHaveLength(1);
      ticks[0]();
      await settle();
      expect(asked).toHaveLength(2);
    } finally {
      clock.mockRestore();
    }
  });

  it("keeps what it shows through a dropped connection", async () => {
    const ticks: (() => void)[] = [];
    const clock = vi.spyOn(window, "setInterval").mockImplementation(((tick: () => void) => {
      ticks.push(tick);
      return ticks.length;
    }) as unknown as typeof window.setInterval);
    try {
      let dropped = false;
      const { element, root } = await shown(() => {
        if (dropped) throw { type: "result", success: false, error: { code: 3, message: "Connection lost" } };
        return ROOM;
      });
      dropped = true;
      ticks[0]();
      await settle();
      await element.updateComplete;
      expect(lines(root).Circuit).toBe("Radiators");
      expect(root.querySelector('[role="alert"]')).toBeNull();
    } finally {
      clock.mockRestore();
    }
  });

  it("shows the last answer at once when the dashboard draws it anew", async () => {
    const { thermostatId } = await shown(() => ROOM);
    const { root } = await shown(() => new Promise(() => undefined), { thermostatId });
    expect(lines(root).Circuit).toBe("Radiators");
  });

  it("follows the thermostat the dashboard hands it", async () => {
    const other = { ...ROOM, circuits: [{ id: "b", name: "Floor", critical: false }] };
    const { element, asked, root } = await shown((message) =>
      message.vt_entry_id === "the other one" ? other : ROOM,
    );
    element.thermostatId = "the other one";
    await element.updateComplete;
    await settle();
    await element.updateComplete;
    expect(asked.map((message) => message.vt_entry_id)).toContain("the other one");
    expect(lines(root).Circuit).toBe("Floor");
  });
});
