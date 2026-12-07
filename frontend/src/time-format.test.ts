// The profile's "Time format" (the owner, 2026-12-07: the page follows it, as Home Assistant's own
// pages do, and the tests cover the languages and the formats): 12 hours with AM/PM, 24 hours, the
// language's own way or the browser's — in every language the page may meet, English and Polish
// with their texts, others with English texts and their own numbers and times.
import { describe, expect, it } from "vitest";
import { formatNumber } from "./format";
import { textsFor } from "./localize";
import { uses12Hours, userLocale } from "./time";
import { axisTicks, clock } from "./timeline";
import type { HomeAssistant } from "./types";
import { momentLabel } from "./why";

const EVENING = Date.UTC(2026, 11, 8, 20, 5);
const MORNING = Date.UTC(2026, 11, 8, 8, 5);

function hass(language: string, time_format?: string): HomeAssistant {
  return { language, locale: { language, ...(time_format ? { time_format } : {}) } } as HomeAssistant;
}

/** The time of day as the page writes it for a language and a profile's time format. */
function written(language: string, format: string | undefined, at: number): string {
  return clock(at, userLocale(hass(language, format)), "UTC");
}

describe("the profile's time format", () => {
  it.each([
    // language, the language's own way, 12 hours, 24 hours — evening and morning
    ["en", ["8:05 PM", "8:05 AM"], ["8:05 PM", "8:05 AM"], ["20:05", "08:05"]],
    ["en-GB", ["20:05", "08:05"], ["8:05 pm", "8:05 am"], ["20:05", "08:05"]],
    ["pl", ["20:05", "08:05"], ["8:05 PM", "8:05 AM"], ["20:05", "08:05"]],
    ["de", ["20:05", "08:05"], ["8:05 PM", "8:05 AM"], ["20:05", "08:05"]],
    ["fr", ["20:05", "08:05"], ["8:05 PM", "8:05 AM"], ["20:05", "08:05"]],
  ])("is followed in %s", (language, own, twelve, twentyFour) => {
    for (const format of [undefined, "language"]) {
      expect([written(language, format, EVENING), written(language, format, MORNING)]).toEqual(own);
    }
    expect([written(language, "12", EVENING), written(language, "12", MORNING)]).toEqual(twelve);
    expect([written(language, "24", EVENING), written(language, "24", MORNING)]).toEqual(twentyFour);
  });

  it("takes the browser's way for 'system'", () => {
    const browser12 = uses12Hours(undefined);
    for (const language of ["en", "pl"]) {
      expect(uses12Hours(userLocale(hass(language, "system")))).toBe(browser12);
    }
  });

  it("writes the hour's two digits only in 24 hours, as Home Assistant does", () => {
    expect(written("en", "12", MORNING)).not.toMatch(/^0/);
    expect(written("pl", "24", MORNING)).toMatch(/^08:05$/);
  });

  it("names the hours on a time axis and a moment with its date the same way", () => {
    const from = Date.UTC(2026, 11, 8, 0, 0);
    const to = from + 24 * 3600 * 1000;
    expect(axisTicks(from, to, false, userLocale(hass("en", "24")), "UTC").map((t) => t.label)).toContain("20:00");
    expect(axisTicks(from, to, false, userLocale(hass("pl", "12")), "UTC").map((t) => t.label)).toContain("8:00 PM");
    expect(momentLabel(EVENING, userLocale(hass("en", "24")), "UTC")).toBe("Dec 8, 20:05");
    expect(momentLabel(EVENING, userLocale(hass("pl", "12")), "UTC")).toBe("8 gru, 8:05 PM");
    expect(momentLabel(MORNING, userLocale(hass("pl")), "UTC")).toBe("8 gru, 08:05");
  });

  it("leaves the texts' language and the numbers as they were", () => {
    for (const format of ["12", "24", "system", "language", undefined]) {
      expect(textsFor(userLocale(hass("pl", format)))).toBe(textsFor("pl"));
      expect(formatNumber(1.5, userLocale(hass("pl", format)), 1)).toBe("1,5");
      expect(formatNumber(1.5, userLocale(hass("en", format)), 1)).toBe("1.5");
    }
  });

  it("keeps to what it is given: no profile, no locale, an unknown format, a tag with its own extension, a bad tag", () => {
    expect(userLocale(undefined)).toBe("en");
    expect(userLocale({ language: "pl" } as HomeAssistant)).toBe("pl");
    expect(userLocale(hass("pl", "13"))).toBe("pl"); // not a format: the language's own way
    expect(userLocale(hass("en-u-hc-h23", "12"))).toBe("en-u-hc-h23"); // its own extension wins
    expect(userLocale(hass("not a language", "24"))).toBe("not a language");
    expect(userLocale(hass("en", "24"))).toBe("en-u-hc-h23");
    expect(userLocale(hass("pl", "12"))).toBe("pl-u-hc-h12");
  });
});
