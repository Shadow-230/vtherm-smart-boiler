import type { ReactiveController, ReactiveControllerHost } from "lit";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { Reconnect } from "./reconnect";
import type { ConnectionEvents } from "./types";

const LOST = { type: "result", success: false, error: { code: 3, message: "Connection lost" } };

function host() {
  const controllers: ReactiveController[] = [];
  const self: ReactiveControllerHost & { updates: number; controllers: ReactiveController[] } = {
    updates: 0,
    controllers,
    addController: (c) => void controllers.push(c),
    removeController: () => undefined,
    requestUpdate: () => void (self.updates += 1),
    updateComplete: Promise.resolve(true),
  };
  return self;
}

/** A connection as home-assistant-js-websocket's older releases have it: the listeners are
 * called on the live list, so one removed while they run makes the next one skipped. */
function connection() {
  const listeners: Array<() => void> = [];
  const self: ConnectionEvents & { ready: () => void; listeners: Array<() => void> } = {
    listeners,
    addEventListener: (_event, listener) => void listeners.push(listener),
    removeEventListener: (_event, listener) => {
      const at = listeners.indexOf(listener);
      if (at >= 0) listeners.splice(at, 1);
    },
    ready: () => listeners.forEach((listener) => listener()),
  };
  return self;
}

async function flush(): Promise<void> {
  for (let i = 0; i < 20; i += 1) await Promise.resolve();
}

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

describe("Reconnect", () => {
  it("leaves a real error to the view", () => {
    const view = host();
    const retry = new Reconnect(view, () => undefined);
    const again = vi.fn();
    expect(retry.dropped({ code: "unknown_error", message: "Boom" }, "burns", again)).toBe(false);
    expect(retry.waiting).toBe(false);
    vi.advanceTimersByTime(60000);
    expect(again).not.toHaveBeenCalled();
  });

  it("reads again when the connection is back, then waits no more", async () => {
    const view = host();
    const link = connection();
    const retry = new Reconnect(view, () => link);
    const again = vi.fn(async () => retry.done("burns"));
    expect(retry.dropped(LOST, "burns", again)).toBe(true);
    expect(retry.waiting).toBe(true);
    expect(view.updates).toBeGreaterThan(0);
    link.ready();
    await flush();
    expect(again).toHaveBeenCalledTimes(1);
    expect(retry.waiting).toBe(false);
    expect(link.listeners).toHaveLength(0);
    vi.advanceTimersByTime(60000);
    expect(again).toHaveBeenCalledTimes(1); // the wait was dropped with it
  });

  it("stays waiting while a read run again drops once more", async () => {
    const link = connection();
    const retry = new Reconnect(host(), () => link);
    const seen: boolean[] = [];
    const again = vi.fn(async () => {
      seen.push(retry.waiting);
      retry.dropped(LOST, "burns", again);
    });
    retry.dropped(LOST, "burns", again);
    link.ready();
    await flush();
    expect(seen).toEqual([true]);
    expect(retry.waiting).toBe(true);
    expect(link.listeners).toHaveLength(1); // listening again
  });

  it("reads again after a growing wait where the connection cannot be reached", async () => {
    const retry = new Reconnect(host(), () => undefined);
    const times: number[] = [];
    const again = vi.fn(async () => {
      times.push(Date.now());
      retry.dropped(3, "days", again); // an older library: the bare code
    });
    const start = Date.now();
    retry.dropped(3, "days", again);
    for (let i = 0; i < 7; i += 1) {
      await vi.advanceTimersByTimeAsync(30000);
    }
    const waits = times.map((t, i) => t - (i ? times[i - 1] : start));
    expect(waits.slice(0, 6)).toEqual([2000, 4000, 8000, 16000, 30000, 30000]);
  });

  it("stops when the view is removed, and goes on when it comes back", async () => {
    const view = host();
    const link = connection();
    const retry = new Reconnect(view, () => link);
    const again = vi.fn(async () => retry.done("journal"));
    retry.dropped(LOST, "journal", again);
    retry.hostDisconnected();
    await flush();
    link.ready();
    await vi.advanceTimersByTimeAsync(60000);
    expect(again).not.toHaveBeenCalled();
    expect(link.listeners).toHaveLength(0);
    retry.hostConnected();
    link.ready();
    await flush();
    expect(again).toHaveBeenCalledTimes(1);
    expect(retry.waiting).toBe(false);
  });

  it("does not arm for a read that fails after the view was removed", async () => {
    const link = connection();
    const retry = new Reconnect(host(), () => link);
    retry.hostDisconnected();
    const again = vi.fn();
    expect(retry.dropped(LOST, "burns", again)).toBe(true);
    expect(link.listeners).toHaveLength(0);
    await vi.advanceTimersByTimeAsync(60000);
    expect(again).not.toHaveBeenCalled();
  });

  it("lets every view hear the connection come back", async () => {
    const link = connection();
    const views = [0, 1, 2].map(() => new Reconnect(host(), () => link));
    const reads = views.map((retry, i) => {
      const again = vi.fn(async () => retry.done(`read${i}`));
      retry.dropped(LOST, `read${i}`, again);
      return again;
    });
    link.ready();
    await flush();
    for (const again of reads) expect(again).toHaveBeenCalledTimes(1);
    expect(link.listeners).toHaveLength(0);
  });

  it("reads each of a view's dropped reads again once", async () => {
    const link = connection();
    const retry = new Reconnect(host(), () => link);
    const charges = vi.fn(async () => retry.done("charges"));
    const request = vi.fn(async () => retry.done("hot_water_request"));
    retry.dropped(LOST, "charges", charges);
    retry.dropped(LOST, "hot_water_request", request);
    retry.dropped(LOST, "charges", charges);
    expect(link.listeners).toHaveLength(1);
    link.ready();
    await flush();
    expect(charges).toHaveBeenCalledTimes(1);
    expect(request).toHaveBeenCalledTimes(1);
    expect(retry.waiting).toBe(false);
  });
});
