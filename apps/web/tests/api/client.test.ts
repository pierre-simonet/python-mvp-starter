import { describe, expect, it } from "vitest";
import { z } from "zod";
import { ApiError, httpApiClient, request } from "../../src/api/client.ts";

type Call = Readonly<{ input: string; init: RequestInit | undefined }>;

function fakeFetch(
  status: number,
  body: unknown,
  headers: Record<string, string> = {},
): { fetch: typeof fetch; calls: Call[] } {
  const calls: Call[] = [];
  const fetchFn = (input: string, init?: RequestInit): Promise<Response> => {
    calls.push({ input, init });
    return Promise.resolve(
      new Response(body === undefined ? null : JSON.stringify(body), { status, headers }),
    );
  };
  return { fetch: fetchFn as typeof fetch, calls };
}

/** Any contract: `request` is generic, these tests don't depend on a business module. */
const Thing = z.object({ id: z.string(), done: z.boolean() });
const thing = { id: "t-1", done: false } as const;

describe("request", () => {
  it("returns the body validated by the contract", async () => {
    const { fetch } = fakeFetch(200, thing);

    expect(await request(fetch, "/api/things/t-1", Thing)).toEqual(thing);
  });

  it("sends a body as JSON with the right content-type", async () => {
    const { fetch, calls } = fakeFetch(201, thing);

    await request(fetch, "/api/things", Thing, { method: "POST", body: JSON.stringify(thing) });

    const headers = new Headers(calls[0]?.init?.headers);
    expect(calls[0]?.input).toBe("/api/things");
    expect(calls[0]?.init?.method).toBe("POST");
    expect(headers.get("content-type")).toBe("application/json");
    expect(headers.get("accept")).toBe("application/json");
  });

  it("turns a problem+json into an ApiError", async () => {
    const { fetch } = fakeFetch(409, {
      type: "about:blank",
      title: "Name already taken",
      status: 409,
      detail: 'A thing named "t-1" already exists.',
    });

    const promise = request(fetch, "/api/things", Thing, { method: "POST", body: "{}" });

    await expect(promise).rejects.toThrow(ApiError);
    await expect(promise).rejects.toMatchObject({
      status: 409,
      message: "Name already taken",
      detail: 'A thing named "t-1" already exists.',
    });
  });

  it("keeps the request ID of a problem+json", async () => {
    const { fetch } = fakeFetch(500, {
      type: "about:blank",
      title: "Internal error",
      status: 500,
      requestId: "req-123",
    });

    await expect(request(fetch, "/api/things", Thing)).rejects.toMatchObject({
      requestId: "req-123",
    });
  });

  it("falls back to the x-request-id header when the body is not a problem", async () => {
    const { fetch } = fakeFetch(503, {}, { "x-request-id": "req-456" });

    await expect(request(fetch, "/api/things", Thing)).rejects.toMatchObject({
      status: 503,
      requestId: "req-456",
    });
  });

  it("reports an HTTP error without a usable body", async () => {
    const { fetch } = fakeFetch(502, undefined);

    await expect(request(fetch, "/api/things", Thing)).rejects.toMatchObject({
      status: 502,
      message: "HTTP error 502",
    });
  });

  it("rejects a response that breaks the contract", async () => {
    const { fetch } = fakeFetch(200, { ...thing, done: "no" });

    await expect(request(fetch, "/api/things", Thing)).rejects.toThrow();
  });
});

describe("httpApiClient error reports", () => {
  it("posts a client error report as JSON", async () => {
    const { fetch, calls } = fakeFetch(204, undefined);
    const report = { source: "render", message: "boom", path: "/" } as const;

    await httpApiClient(fetch).reportError(report);

    expect(calls[0]?.input).toBe("/api/client-errors");
    expect(calls[0]?.init?.method).toBe("POST");
    expect(calls[0]?.init?.body).toBe(JSON.stringify(report));
  });

  it("fails when the API refuses a report, so the refusal is not silently lost", async () => {
    const { fetch } = fakeFetch(400, {
      type: "about:blank",
      title: "Invalid request",
      status: 400,
    });

    await expect(
      httpApiClient(fetch).reportError({ source: "render", message: "boom", path: "/" }),
    ).rejects.toMatchObject({ status: 400 });
  });
});

// One describe per module: removing a module removes its block.
const category = {
  id: "0190a6f1-0000-7000-8000-000000000001",
  name: "Rent",
  kind: "expense",
  createdAt: "2026-01-15T09:30:00.000Z",
} as const;

describe("httpApiClient categories", () => {
  it("lists the categories from /api/categories", async () => {
    const { fetch, calls } = fakeFetch(200, { items: [category] });

    expect(await httpApiClient(fetch).listCategories()).toEqual([category]);
    expect(calls[0]?.input).toBe("/api/categories");
  });

  it("creates a category with a POST to /api/categories", async () => {
    const { fetch, calls } = fakeFetch(201, category);

    expect(await httpApiClient(fetch).createCategory({ name: "Rent", kind: "expense" })).toEqual(
      category,
    );
    expect(calls[0]?.input).toBe("/api/categories");
    expect(calls[0]?.init?.method).toBe("POST");
    expect(calls[0]?.init?.body).toBe(JSON.stringify({ name: "Rent", kind: "expense" }));
  });
});
