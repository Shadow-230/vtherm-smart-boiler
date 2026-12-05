import { describe, expect, it } from "vitest";
import { connectionDropped, errorInfo, errorText } from "./errors";
import { RANGE_REFUSALS } from "./range";

/** How home-assistant-js-websocket 9.9.0 rejects a command when the connection drops. */
const LOST = { type: "result", success: false, error: { code: 3, message: "Connection lost" } };

describe("errorInfo", () => {
  it("reads Home Assistant's error answer", () => {
    expect(errorInfo({ code: "not_running", message: "Smart Boiler is not running" })).toEqual({
      code: "not_running",
      message: "Smart Boiler is not running",
    });
  });

  it("reads the error inside a whole result", () => {
    expect(errorInfo(LOST)).toEqual({ code: 3, message: "Connection lost" });
    expect(errorInfo({ error: { code: "unknown_error" } })).toEqual({ code: "unknown_error" });
  });

  it("reads a bare code, a text and an Error", () => {
    expect(errorInfo(3)).toEqual({ code: 3 });
    expect(errorInfo("Timed out")).toEqual({ message: "Timed out" });
    expect(errorInfo(new Error("Boom"))).toEqual({ message: "Boom" });
  });

  it("finds nothing in what has neither", () => {
    for (const err of [undefined, null, {}, [], "", "  ", Number.NaN, { error: {} }, { message: 7 }, new Error("")]) {
      expect(errorInfo(err)).toEqual({});
    }
  });

  it("does not loop on an error inside itself", () => {
    const looped: { error?: unknown } = {};
    looped.error = looped;
    expect(errorInfo(looped)).toEqual({});
  });
});

describe("connectionDropped", () => {
  it("knows the library's dropped connection in every shape", () => {
    expect(connectionDropped(LOST)).toBe(true);
    expect(connectionDropped(3)).toBe(true);
    expect(connectionDropped({ code: 3, message: "Connection lost" })).toBe(true);
    expect(connectionDropped(1)).toBe(true); // it could not connect
  });

  it("takes nothing else for one", () => {
    for (const err of [2, 4, { code: "not_running" }, { code: "3" }, new Error("Connection lost"), "Connection lost", {}]) {
      expect(connectionDropped(err)).toBe(false);
    }
  });
});

describe("errorText", () => {
  it("gives Home Assistant's message", () => {
    expect(errorText({ code: "home_assistant_error", message: "Entity not found" }, "pl")).toBe("Entity not found");
    expect(errorText(new Error("Boom"), "en")).toBe("Boom");
    expect(errorText("Timed out", "en")).toBe("Timed out");
  });

  it("says in the page's words that the connection dropped", () => {
    expect(errorText(LOST, "en")).toBe("the connection to Home Assistant dropped; try again");
    expect(errorText(3, "pl")).toBe("połączenie z Home Assistant zostało przerwane, spróbuj ponownie");
  });

  it("gives a code without a message", () => {
    expect(errorText(2, "en")).toBe("error code 2");
    expect(errorText({ code: "unknown_error" }, "pl")).toBe("błąd o kodzie unknown_error");
  });

  it("tells a range the plugin refuses in the page's words, in its language", () => {
    const refused = { code: "window_too_long", message: "The window is longer than the 8 days the plugin keeps" };
    expect(errorText(refused, "pl")).toBe("Zakres jest dłuższy niż 8 dni, które przechowuje wtyczka.");
    expect(errorText({ error: { code: "window_reversed" } }, "en")).toBe("The range ends before it starts.");
    for (const code of RANGE_REFUSALS) {
      for (const language of ["en", "pl"]) {
        const text = errorText({ code }, language);
        expect(text).not.toContain("range.refused");
        expect(text).not.toContain("{");
      }
    }
  });

  it("never says [object Object]", () => {
    for (const err of [undefined, null, {}, { type: "result" }, { error: {} }, [], Symbol("x"), () => 1]) {
      expect(errorText(err, "en")).toBe("no details given");
      expect(errorText(err, "pl")).toBe("brak szczegółów");
    }
  });
});
