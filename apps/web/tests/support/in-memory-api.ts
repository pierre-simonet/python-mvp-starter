import type {
  CategoryDto,
  ClientErrorReport,
  CreateCategoryRequest,
} from "@/api/generated/contracts.ts";
import { type ApiClient, ApiError } from "../../src/api/client.ts";

/** Request ID the fake puts on its errors, like the API's `x-request-id`. */
export const FAKE_REQUEST_ID = "0190a6f1-0000-7000-8000-00000000abcd";

/** Initial state, one optional key per module: a module adds its key, removing it removes it. */
type InitialState = Readonly<{ categories?: readonly CategoryDto[] }>;

/** Fake API client: same contract as the HTTP client, in-memory state. */
export function inMemoryApi(
  initial: InitialState = {},
): ApiClient & { readonly reports: readonly ClientErrorReport[] } {
  let categories: readonly CategoryDto[] = initial.categories ?? [];
  let reports: readonly ClientErrorReport[] = [];
  let next = categories.length;
  return {
    get reports() {
      return reports;
    },
    listCategories: () => Promise.resolve(categories),
    createCategory: (input: CreateCategoryRequest) => {
      const name = input.name.toLowerCase();
      if (categories.some((category) => category.name.toLowerCase() === name)) {
        return Promise.reject(
          new ApiError(
            409,
            "Name already taken",
            `Category "${input.name}" already exists.`,
            FAKE_REQUEST_ID,
          ),
        );
      }
      next += 1;
      const created: CategoryDto = {
        id: `0190a6f1-0000-7000-8000-${String(next).padStart(12, "0")}`,
        name: input.name,
        kind: input.kind,
        createdAt: "2026-01-15T09:30:00.000Z",
      };
      categories = [created, ...categories];
      return Promise.resolve(created);
    },
    reportError: (report) => {
      reports = [...reports, report];
      return Promise.resolve();
    },
  };
}
