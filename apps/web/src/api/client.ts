// Typed HTTP client: every response is validated by the contract generated from the API's
// schemas (`uv run poe contracts-gen` writes src/api/generated/contracts.ts).
// An HTTP error becomes an ApiError carrying the problem+json title and the request ID.

import type { z } from "zod";
import {
  type CategoryDto,
  CategoryListSchema,
  CategorySchema,
  type ClientErrorReport,
  type CreateCategoryRequest,
  ProblemSchema,
} from "@/api/generated/contracts.ts";

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string | undefined;
  /** Finds the matching lines in the API logs; shown to the user as a reference. */
  readonly requestId: string | undefined;

  constructor(
    status: number,
    title: string,
    detail: string | undefined,
    requestId: string | undefined,
  ) {
    super(title);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.requestId = requestId;
  }
}

export type ApiClient = Readonly<{
  listCategories: () => Promise<readonly CategoryDto[]>;
  createCategory: (input: CreateCategoryRequest) => Promise<CategoryDto>;
  /** Sends a browser error to the API logs. */
  reportError: (report: ClientErrorReport) => Promise<void>;
}>;

type Fetch = (input: string, init?: RequestInit) => Promise<Response>;

const JSON_HEADERS = { accept: "application/json", "content-type": "application/json" } as const;

/** GET or send JSON, validate the answer with `schema`, turn an HTTP error into an ApiError. */
export async function request<Schema extends z.ZodType>(
  fetchFn: Fetch,
  path: string,
  schema: Schema,
  init: RequestInit = {},
): Promise<z.output<Schema>> {
  const headers = new Headers(init.headers);
  headers.set("accept", "application/json");
  if (init.body !== undefined) {
    headers.set("content-type", "application/json");
  }
  const response = await fetchFn(path, { ...init, headers });
  const body: unknown = await response.json().catch(() => undefined);
  if (!response.ok) {
    const problem = ProblemSchema.safeParse(body);
    // The header is there even when the body is not a problem (a proxy, a crash).
    const requestId = response.headers.get("x-request-id") ?? undefined;
    throw problem.success
      ? new ApiError(
          response.status,
          problem.data.title,
          // The API omits an absent field; the generated schema also accepts null.
          problem.data.detail ?? undefined,
          problem.data.requestId ?? requestId,
        )
      : new ApiError(response.status, `HTTP error ${response.status}`, undefined, requestId);
  }
  return schema.parse(body);
}

export function httpApiClient(fetchFn: Fetch = (input, init) => fetch(input, init)): ApiClient {
  return {
    listCategories: async () => {
      const list = await request(fetchFn, "/api/categories", CategoryListSchema);
      return list.items;
    },
    createCategory: (input) =>
      request(fetchFn, "/api/categories", CategorySchema, {
        method: "POST",
        body: JSON.stringify(input),
      }),
    reportError: async (report) => {
      const response = await fetchFn("/api/client-errors", {
        method: "POST",
        headers: JSON_HEADERS,
        body: JSON.stringify(report),
      });
      if (!response.ok) {
        // A refused report (400, 413…) must be visible, not silently lost.
        throw new ApiError(
          response.status,
          `Error report refused (HTTP ${response.status})`,
          undefined,
          response.headers.get("x-request-id") ?? undefined,
        );
      }
    },
  };
}
