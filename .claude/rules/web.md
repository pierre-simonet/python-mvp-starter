---
paths:
  - "apps/web/**/*.ts"
  - "apps/web/**/*.tsx"
---

# Web: React, TanStack Query, shadcn/ui

- One feature per `src/features/<module>/` folder: data hooks (`use-xxx.ts`) and page components.
- Server data only through TanStack Query (`useQuery`, `useMutation` + `invalidateQueries`). No `useEffect` + `fetch`.
- Query keys live in `src/api/query-keys.ts`. A mutation invalidates every key whose data it changes, other modules' included (a new record changes a total shown in another tab).
- HTTP calls only through `ApiClient` (`src/api/client.ts`), which validates every response with the generated contracts (`src/api/generated/contracts.ts`, from the API's Pydantic schemas: `uv run poe contracts-gen`, never edited by hand). Add a method to the `ApiClient` type, to `httpApiClient` and to the `tests/support/in-memory-api.ts` fake.
- The client is injected by `ApiProvider`: tests render the page with an in-memory fake (`renderWithApi`), never a `vi.mock` of fetch.
- Forms: validate with the contract's request schema before sending, errors shown with `FieldError`; API errors shown with `<ApiErrorDetails error={…} />` (`src/api/api-error-details.tsx`): the detail plus the request ID as a reference.
- Unexpected errors (render, queries and mutations that fail in the browser, unhandled ones) are already reported to the API logs by `src/main.tsx` (`src/observability/`). Don't catch them silently; never `console.log`.
- Always handle the loading (`Skeleton`), error (`Alert`) and empty states.
- Money, calendar days and timestamps are shown with `src/lib/format.ts` (`formatMoney`, `formatDay`, `formatDateTime`); a label map or format used by two pages moves there too.
- shadcn components live in `src/components/ui/`: add them with `pnpm --filter web exec shadcn add <component>`. They can be edited, but stay close to the original.
- Internal imports use the `@/` alias. UI copy and code in English.
- Testing Library tests query by accessible role and label (`getByRole`, `getByLabelText`), interactions with `userEvent`.
