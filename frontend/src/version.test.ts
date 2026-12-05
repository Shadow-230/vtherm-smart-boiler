import { describe, expect, it } from "vitest";
import { isStale, versionOf } from "./version";

describe("the page left open over an update", () => {
  it("reads its own version from the address it was loaded from", () => {
    expect(versionOf("http://ha.local:8123/vtherm_smart_boiler_frontend/vtherm-smart-boiler-panel.js?v=0123456789ab")).toBe(
      "0123456789ab",
    );
    expect(versionOf("file:///preview/vtherm-smart-boiler-panel.js")).toBeNull();
    expect(versionOf("not a url")).toBeNull();
  });

  it("is stale only where the plugin serves another version than the one running", () => {
    expect(isStale("aaa", "bbb")).toBe(true);
    expect(isStale("aaa", "aaa")).toBe(false);
    // Not known on either side — the preview, an older plugin, a page not served yet: no notice.
    expect(isStale(null, "bbb")).toBe(false);
    expect(isStale("aaa", null)).toBe(false);
    expect(isStale("aaa", undefined)).toBe(false);
    expect(isStale("aaa", "")).toBe(false);
  });
});
