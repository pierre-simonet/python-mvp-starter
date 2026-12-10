import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../../src/api/client.ts";
import { ClientErrorReportSchema } from "../../src/api/generated/contracts.ts";
import {
  createErrorReporter,
  isReportable,
  toReport,
} from "../../src/observability/report-error.ts";
import { inMemoryApi } from "../support/in-memory-api.ts";

describe("toReport", () => {
  it("cuts oversized input to what the API's contract accepts", () => {
    const error = new Error("x".repeat(20_000));
    error.stack = "y".repeat(20_000);

    const report = toReport(error, "render", `/${"z".repeat(1000)}?q=secret`);

    expect(ClientErrorReportSchema.safeParse(report).success).toBe(true);
  });

  it("keeps the message, the stack and the page", () => {
    const error = new TypeError("Cannot read properties of undefined");

    const report = toReport(error, "render", "/items");

    expect(report).toMatchObject({
      source: "render",
      message: "Cannot read properties of undefined",
      path: "/items",
    });
    expect(report.stack).toContain("TypeError");
  });

  it("adds the component stack of a render error", () => {
    const report = toReport(new Error("boom"), "render", "/", "\n    at ItemList");

    expect(report.stack).toContain("Component stack:\n    at ItemList");
  });

  it("bounds the message and the stack to what the API accepts", () => {
    const error = new Error("x".repeat(5000));
    error.stack = "y".repeat(20_000);

    const report = toReport(error, "query", "/");

    expect(report.message).toHaveLength(1000);
    expect(report.stack).toHaveLength(5000);
  });

  it("never sends a query string or a fragment", () => {
    expect(toReport("boom", "unhandled", "/search?email=someone@example.com#top").path).toBe(
      "/search",
    );
  });

  it("accepts a thrown value that is not an Error", () => {
    expect(toReport("plain string", "unhandled", "/")).toEqual({
      source: "unhandled",
      message: "plain string",
      path: "/",
    });
  });
});

describe("isReportable", () => {
  it("skips errors the API answered and logged, with a request ID", () => {
    expect(isReportable(new ApiError(409, "Name already taken", undefined, "req-1"))).toBe(false);
  });

  it("keeps errors the API never saw", () => {
    expect(isReportable(new TypeError("Failed to fetch"))).toBe(true);
    expect(isReportable(new ApiError(502, "HTTP error 502", undefined, undefined))).toBe(true);
  });
});

describe("createErrorReporter", () => {
  it("sends reportable errors and ignores errors the API logged", () => {
    const api = inMemoryApi();
    const report = createErrorReporter(api, () => "/");

    report(new TypeError("Failed to fetch"), "query");
    report(new ApiError(500, "Internal error", undefined, "req-1"), "query");

    expect(api.reports).toEqual([
      expect.objectContaining({ source: "query", message: "Failed to fetch" }),
    ]);
  });

  it("sends each distinct error once, and at most 10 per page", () => {
    const api = inMemoryApi();
    const report = createErrorReporter(api, () => "/");

    for (let tick = 0; tick < 5; tick += 1) {
      report(new Error("polling failed"), "query");
    }
    for (let index = 0; index < 20; index += 1) {
      report(new Error(`error ${index}`), "unhandled");
    }

    expect(api.reports.filter((sent) => sent.message === "polling failed")).toHaveLength(1);
    expect(api.reports).toHaveLength(10);
  });

  it("never throws when the report itself fails", async () => {
    const errors = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const api = { ...inMemoryApi(), reportError: () => Promise.reject(new Error("offline")) };
    const report = createErrorReporter(api, () => "/");

    expect(() => report(new Error("boom"), "render")).not.toThrow();
    await vi.waitFor(() => expect(errors).toHaveBeenCalled());
    errors.mockRestore();
  });
});
