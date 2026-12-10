import { describe, expect, it } from "vitest";
import { formatDateTime, formatDay, formatMoney } from "@/lib/format.ts";

describe("formatMoney", () => {
  it.each([
    [{ amountMinor: 123_456, currency: "EUR" }, "€1,234.56"],
    [{ amountMinor: -1234, currency: "EUR" }, "-€12.34"],
    [{ amountMinor: 0, currency: "EUR" }, "€0.00"],
  ])("formats minor units in their currency (%o)", (value, expected) => {
    expect(formatMoney(value)).toBe(expected);
  });

  it("uses the currency's own number of minor digits", () => {
    const yen = formatMoney({ amountMinor: 500, currency: "JPY" });

    expect(yen).toContain("500");
    expect(yen).not.toContain("5.00");
  });
});

describe("formatDay", () => {
  it("shows a calendar day as written, whatever the browser's time zone", () => {
    expect(formatDay("2026-01-01")).toBe("1 Jan 2026");
  });
});

describe("formatDateTime", () => {
  it("shows an ISO timestamp in the browser's time zone (tests run in America/New_York)", () => {
    expect(formatDateTime("2026-11-23T12:00:00.000Z")).toBe("23 Nov 2026, 07:00");
  });
});
