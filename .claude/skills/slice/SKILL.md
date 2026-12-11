---
name: slice
description: Builds one complete vertical feature slice end to end (SQLAlchemy table and Alembic migration, domain, use cases, SQLAlchemy adapter, FastAPI route with Pydantic schemas, generated zod contracts, React page) by copying the reference slice (`category` in the starter), test first, one commit per layer, with PostgreSQL search when needed (full text, pg_trgm, pgvector with the local embeddings service). Use with /slice <feature>, or when asked to add a new entity, resource, screen or search. For one behavior inside an existing slice, use /tdd instead.
argument-hint: <feature, e.g. "transactions: record and list cash transactions">
---

# Slice: $ARGUMENTS

Build this feature from the database to the screen by copying the reference slice layer by layer: the module `CLAUDE.md` names (`category` in the starter; once removed, the first module built from it). Follow `CLAUDE.md` and `.claude/rules/`. Aim for about 20 to 30 minutes per slice, one entity with all of its operations.

## 0. Frame (2 minutes, in the chat)

This step replaces any separate brainstorming, design document or plan: do not write a spec file.

**When `docs/brief.md` has a Model line for this slice** (written by `/kickoff`), restate it in one sentence, add only what it leaves open, and go to § 1. Otherwise:

- Restate the feature in one sentence.
- Fields with their types: money → `Money` (integer minor units + currency), timestamps → aware `datetime` / `timestamptz`, calendar days → `date`, closed sets → `Literal[...]` + text `CHECK`, links → foreign key.
- The operations: every one the subject gives this entity (create, list, edit, delete, move…), all in this slice; create + list when nothing more is asked. Then the business rules, and the error of each rule (409 conflict, 422 rule, 404 missing).
- Names: module package in the singular (`transaction`), table in the singular snake_case (`transaction`), URL and route module in the plural (`/api/transactions`, `routes/transactions.py`).
- Ask only the questions that block the model; otherwise state your assumptions and go.

## 1. Layers, in order

Before the first layer, note the base commit in the chat: `git rev-parse --short HEAD` ("Base: `a1b2c3d`"). § 6 proposes the review from it.

Inside each layer: test first (red, green, refactor) with **only that test file**. The green run and the commit are **one command**, so a commit costs no extra round trip and a red test is never committed: `uv run pytest <file> -q && git add <files> && git commit -q -m "<message>"` (web: `pnpm --filter web exec vitest run <file> && git add … && git commit -q -m "…"`). A slice with several operations covers them all in each layer: one commit per layer, not per operation. The Stop hook runs the full checks for what changed when you hand back. `<module>` is the singular, `<modules>` the plural. Paths below are under `apps/api/src/api/` and `apps/api/tests/` unless they start with `apps/web` or `e2e`.

| # | Copy from (`category`) | Create | Test | Commit |
| --- | --- | --- | --- | --- |
| 1 | the `category` table in `infrastructure/db/tables.py`, migration `*_0002_create_category.py` | the `<module>` table in `tables.py`, then `uv run poe db-new create_<module>`, **read and fix** the migration, `uv run poe db-migrate` | `integration/test_migrations.py` (drift + round trip) runs at hand-back | `feat(db): create <module> table` |
| 2 | `domain/category/category.py` | `domain/<module>/<module>.py` | `domain/test_<module>.py` | `feat(api): add <module> domain` |
| 3 | `application/category/*.py`; in `tests/support/`: `in_memory_category_repository.py`, `category_builder.py`, `contracts/category_repository_contract.py`, `test_in_memory_category_repository.py` | the port `<module>_repository.py` + one use case per file; the fake, builder and contract suite | `application/test_<use_case>.py`, `support/test_in_memory_<module>_repository.py` | `feat(api): add <module> use cases` |
| 4 | `infrastructure/category/sqlalchemy_category_repository.py` | `infrastructure/<module>/sqlalchemy_<module>_repository.py` | `integration/test_sqlalchemy_<module>_repository.py` (the contract on PostgreSQL + database-only cases) | `feat(api): add sqlalchemy <module> repository` |
| 5 | `http/schemas/category.py`, `http/routes/categories.py` | `http/schemas/<module>.py`, `http/routes/<modules>.py`, the wiring (§ 2), then `uv run poe contracts-gen` | `http/test_<modules>.py` | `feat(api): expose <modules> routes` |
| 6 | `apps/web/src/features/category/use-categories.ts`, `categories-page.tsx` | `apps/web/src/features/<module>/use-<modules>.ts`, `<modules>-page.tsx`, the wiring (§ 2) | `apps/web/tests/features/<module>/<modules>-page.test.tsx` | `feat(web): add <modules> page` |
| 7 | `e2e/categories.spec.ts` | `e2e/<modules>.spec.ts` (happy path only, if time allows) | `uv run poe e2e` | `test(e2e): cover <modules> happy path` |

Layer details:

- **Table and migration**: needs PostgreSQL (`uv run poe db-up`). Autogenerate misses CHECK constraints and writes renames as drop + add: add the CHECK by hand (`sa.CheckConstraint(..., name=op.f("<table>_<name>_check"))`), keep the naming convention. Always a `downgrade`. Never edit an applied migration.
- **Domain**: a frozen record, a `NewType` ID, a frozen dataclass per error kind, a factory returning a `Result`. The limits (`<MODULE>_NAME_MAX_LENGTH`) live here; the wire schema imports them. No framework import (an architecture test checks it).
- **Use cases**: a frozen dataclass with `__call__`, depending on the port (`Protocol`), plus `Clock` and `IdGenerator` when they create something. The fake reproduces the port contract, uniqueness included, and the contract suite proves it: a class `<Module>RepositoryContract` with an abstract `repository` fixture, subclassed by `Test…` classes for the fake (unit) and the adapter (integration). Seed through the port only. Clock and IDs: `fixed_clock`, `sequential_ids()`, `uuid_n(n)` from `tests/support/fixtures.py`.
- **Adapter**: SQLAlchemy Core on the `tables.py` table; row → domain with a guard on constrained text. Uniqueness: `insert(...).on_conflict_do_nothing(index_elements=[<exact target>]).returning(<table>.c.id)`, then `.first() is None` means the conflict happened (never `rowcount`: it stays -1 on an INSERT); never a prior check. Read with a deterministic order (`created_at desc, id`) and a limit. The integration test subclasses the contract with `clean_engine`; only cases PostgreSQL alone can check (a CHECK refusing raw SQL) are written there by hand.
- **Route**: request body a `StrictRequest`, response a `WireModel` returned by the function (its annotation is the response schema), timestamps typed `UtcDatetime` (serialized `…Z` whatever the database session time zone); errors through an exhaustive `match` + `assert_never` into `ProblemError`, declared with `responses=problem_responses(...)`. Log each business event once at `info` with identifiers and closed values: `logger.info("<module> created", <module>_id=str(x.id), kind=x.kind)`; the route test asserts that line with `memory_logger()` (like `test_logs_one_business_event_with_the_id_and_kind_only`). Then `uv run poe contracts-gen`: `contracts/openapi.json` and `apps/web/src/api/generated/contracts.ts` go in the same commit.
- **Page**: TanStack Query hooks (`invalidateQueries` after a mutation); loading (`Skeleton`), error (`Alert` with `<ApiErrorDetails error={…} />`) and empty states; the form validated with the generated request schema before sending. Unexpected browser errors are reported by `main.tsx`: nothing to add.

## 2. Wiring outside the new files

Easy to forget; each group goes in its layer's commit. Example module: `transaction` / `transactions`.

**Layer 5**, four Python files:

```python
# http/app.py
from api.application.transaction.create_transaction import CreateTransaction
from api.application.transaction.list_transactions import ListTransactions
from api.http.routes.transactions import transaction_routes
#   in AppDependencies:
    create_transaction: CreateTransaction
    list_transactions: ListTransactions
#   in build_app, after the category router:
    app.include_router(
        transaction_routes(
            create_transaction=deps.create_transaction,
            list_transactions=deps.list_transactions,
            logger=deps.logger,
        )
    )

# main.py (create_app)
transactions = SqlAlchemyTransactionRepository(engine)
#   in AppDependencies(...):
            create_transaction=CreateTransaction(
                transactions=transactions, clock=system_clock, ids=uuid_generator
            ),
            list_transactions=ListTransactions(transactions=transactions),

# export_openapi.py: a stub repository like _NoRepository, then the same two fields.

# tests/support/app_factory.py
#   parameter:  transactions: TransactionRepository | None = None,
#   body:       transaction_repository = transactions or InMemoryTransactionRepository()
#   in AppDependencies(...):
            create_transaction=CreateTransaction(
                transactions=transaction_repository, clock=fixed_clock, ids=sequential_ids()
            ),
            list_transactions=ListTransactions(transactions=transaction_repository),
```

**Layer 6**, five web files:

```ts
// apps/web/src/api/client.ts: import the DTO, request type and schemas from
// "@/api/generated/contracts.ts", then in ApiClient:
  listTransactions: () => Promise<readonly TransactionDto[]>;
  createTransaction: (input: CreateTransactionRequest) => Promise<TransactionDto>;
//   in httpApiClient:
    listTransactions: async () => {
      const list = await request(fetchFn, "/api/transactions", TransactionListSchema);
      return list.items;
    },
    createTransaction: (input) =>
      request(fetchFn, "/api/transactions", TransactionSchema, {
        method: "POST",
        body: JSON.stringify(input),
      }),

// apps/web/tests/api/client.test.ts: a describe of its own, like "httpApiClient categories".

// apps/web/tests/support/in-memory-api.ts
//   InitialState gets `transactions?: readonly TransactionDto[]`; the same rules as the API
//   (a 409 or 422 as an ApiError with FAKE_REQUEST_ID).

// apps/web/src/api/query-keys.ts
  transactions: ["transactions"],

// apps/web/src/app.tsx, in MODULES (the first entry opens: put the demo's main module first)
  { value: "transactions", label: "Transactions", page: <TransactionsPage /> },
```

Nothing fails if you forget the `MODULES` entry: check the tab in the browser.

**Layer 7**: the spec opens its own tab first (`openCategories` in `e2e/categories.spec.ts`), so adding a module never breaks another module's spec.

## 3. Beyond the reference slice

`category` has no money, foreign key, route params, update, delete or filters. When the feature needs them:

- **Money**: columns `<name>_minor BigInteger` + `<name>_currency CHAR(3)`; an optional pair gets `CHECK ((<name>_minor IS NULL) = (<name>_currency IS NULL))` and is read with `money_or_null` (`infrastructure/db/columns.py`). On the wire, a `MoneyDto(WireModel)` with `amount_minor: int` and `currency: Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]` (camelCase `amountMinor` on the wire; shown with `formatMoney` in the web app). Compute with `add_money` / `sum_money`, a share or a rate with `multiply_money(value, Ratio(numerator=20, denominator=100))`, which rounds half away from zero. Never `float`, never `round()` (it rounds half to even).
- **Calendar day** (a due date, a booking day): a `Date` column, `datetime.date` in the domain and on the wire (zod `z.iso.date()`, shown with `formatDay`). psycopg reads and writes it as is.
- **Foreign key**: `ForeignKey("parent.id")` + an index on the column. In the adapter, catch `IntegrityError` whose `orig.sqlstate == "23503"` and return an outcome (`"unknown_<parent>"`), as `"name_taken"` does; otherwise it becomes a 500. Map it to 422 (or 404 when the parent is in the URL).
- **By ID**: `@router.get("/api/<modules>/{<module>_id}")` with a `UUID` parameter (FastAPI answers 400 on a malformed one), a `NotFound` error kind, a 404.
- **Update**: `PATCH` with a `StrictRequest` of optional fields (`field: T | None = None`, and `model_fields_set` to tell "absent" from "null"); 404 when missing.
- **Delete**: `status_code=204`, `response_class=Response`; 404 when missing.
- **Filters**: query parameters with `Annotated[..., Query()]`: dates as `date`, closed sets as the domain `Literal`, and always `limit: Annotated[int, Query(ge=1, le=100)] = 20`.
- **Free-text ids** (an id from an imported file): `Text` with a length CHECK and `COLLATE "C"`, so PostgreSQL orders them byte by byte like Python's `<`. Add an "equal date, ids in byte order" case to the contract suite.
- **Pagination**, when a list outgrows one screen: keyset, not offset. `limit`, `sort` (a `Literal` of sortable columns) and `cursor` (the last row's sort value and id, base64url JSON validated with a Pydantic model); `WHERE (sort_col, id) < (:value, :id)` for a descending order, `LIMIT limit + 1` to know whether there is a next page; response `{items, nextCursor}`; an index matching the order. Web: `useInfiniteQuery`, the sort in the query key.

### Import a data file

Import a shipped dataset through a route, never by hand in psql, so the demo can replay it: `uv run poe dataset-post <file.json> /api/<modules>/import` (against `uv run poe dev`) prints the counts. From Git Bash, drop the leading slash (`api/<modules>/import`): it rewrites `/api/…` into a Windows path.

- **Schema**: one `StrictRequest` per record, reusing the domain's closed sets, with the file's own field names (an `alias` per field if they are snake_case already); the request is `records: Annotated[tuple[Record, ...], Field(min_length=1, max_length=N)]`; the response `{inserted, skipped}`.
- **Body limit**: add the route to `BodyLimits(by_path=...)` in `http/app.py`, sized in bytes for the file (1 MiB by default).
- **Browser**: read the file with `file.text()`, `JSON.parse` in a try, `safeParse` with the generated schema; report the first problems with their record index and field; nothing is sent while the file is invalid. CSV only when the subject ships one (`pnpm add papaparse --filter web`, then `pnpm audit`); amounts stay text matched by `/^-?\d+(\.\d{1,2})?$/` and become minor units with integer arithmetic.
- **Adapter**: one `insert(...).on_conflict_do_nothing(index_elements=[<natural key>]).returning(<key>)`: the returned keys are the inserted ones. Re-importing the same file inserts 0: test it. An id repeated inside one file: the first occurrence wins, in the fake too (a contract case).
- **Logs**: one `info` line with the counts, never the records.

### Status workflow (a ticket, an order, an approval)

- **Domain**: the closed set as a `Literal`, a `TRANSITIONS: Final[Mapping[Status, frozenset[Status]]]`, a pure `change_status(record, to, now) -> Result[..., InvalidTransition]`. Test every allowed move and at least one refused move per state.
- **Database**: `Text` + CHECK, a server default for the first state, an index `(status, <list order>)` when the list filters on it.
- **Port and adapter**: `change_status(id, from_, to, at)` updates `WHERE id = :id AND status = :from_`, so a concurrent change answers not found or a conflict instead of overwriting (a contract case).
- **Route**: `PATCH /api/<modules>/{id}/status` with `{status}`; 404 when missing, 409 for `InvalidTransition`. The page shows one button per allowed target and invalidates every key that counts or lists by status.

### Computed on read (a ranking, totals, a dashboard)

- **Domain**: a pure function from the rows it needs to the result, every rule tested on hand-built rows.
- **Port**: read-only and narrow (`application/<module>/<source>_reader.py`), only the columns the computation needs. The writing module's repository stays untouched.
- **Fake**: returns the rows it was given: **no contract suite**.
- **Adapter**: on the other module's table, conversions shared through `columns.py`. Its integration test seeds the table **through the writing module's port**, then checks the mapping and a list longer than any default limit.

## 4. Search

All in PostgreSQL (the extensions are enabled):

| Need | Technique |
| --- | --- |
| Records by the words in their text | Full text: a generated `tsvector` column + GIN index |
| A search box on a name: partial input, typos | Trigrams (`pg_trgm`): `word_similarity` + GIN index |
| By meaning (synonyms, another language) | Vectors (`pgvector`), **only with an embeddings source** |

Expose it as `GET /api/<modules>?q=…` with `q: Annotated[str, Query(min_length=1, max_length=100)]` and a bounded `limit`.

In `tables.py` and the migration (use the `'simple'` configuration unless the content language is known):

```python
Column("search", TSVECTOR, Computed("to_tsvector('simple', label || ' ' || coalesce(note, ''))", persisted=True)),
Index("<table>_search_idx", "search", postgresql_using="gin"),
Index("<table>_label_trgm_idx", func.lower(<table>.c.label), postgresql_using="gin",
      postgresql_ops={"lower_1": "gin_trgm_ops"}),
```

Check the generated migration: write the trigram index with `op.execute("CREATE INDEX <table>_label_trgm_idx ON <table> USING gin (lower(label) gin_trgm_ops)")` if autogenerate gets it wrong. Never insert `search`, never put it in a DTO.

Queries (values always bound, never formatted into SQL):

```python
# Full text, websearch syntax ("exact phrase", -excluded), ranked.
query = func.websearch_to_tsquery("simple", q)
select(t.c.id, t.c.label, func.ts_rank(t.c.search, query).label("rank")).where(
    t.c.search.op("@@")(query)
).order_by(text("rank DESC")).limit(limit)

# Trigrams: "slak" finds "Slack subscription". word_similarity (<%), not similarity (%).
needle = q.lower()
select(t.c.id, t.c.label).where(literal(needle).op("<%")(func.lower(t.c.label))).order_by(
    func.word_similarity(needle, func.lower(t.c.label)).desc(), t.c.id
).limit(limit)
```

The index expression (`lower(label)`) must be exactly the query's, or PostgreSQL scans the table.

**Vectors, only with an embeddings source.** Claude has no embeddings endpoint. Local first (no key, data stays on the machine): `uv run poe embeddings-up` (Ollama + `bge-m3`, 1024 dimensions; `uv run poe preflight` shows `Embeddings … ready`). Then copy from `templates/embeddings/` next to this file:

| Template | Destination |
| --- | --- |
| `embedder.py.txt` | `application/shared/embedder.py` (the port) |
| `ollama_embedder.py.txt` | `infrastructure/embeddings/ollama_embedder.py` |
| `test_ollama_embedder.py.txt` | `tests/infrastructure/test_ollama_embedder.py` |

- Config: optional `EMBEDDINGS_URL` (http or https), `EMBEDDINGS_MODEL=bge-m3`, `EMBEDDINGS_DIMENSIONS=1024` in `config.py` (+ tests); in `main.py`: `OllamaEmbedder(...)` when set, else `UnavailableEmbedder()`, and `optional_checks={"embeddings": embedder.is_up}`. `EMBEDDINGS_URL=http://127.0.0.1:11434` goes in `.env` (written by the developer: the agent can't edit it) and commented in `.env.example`.
- Column `embedding` as raw `vector(1024)` in the migration (`op.execute`), nullable, + `CREATE INDEX <table>_embedding_idx ON <table> USING hnsw (embedding vector_cosine_ops)`; in `tables.py` declare it with `sa.types.UserDefinedType` or leave it out of `tables.py` and query it with `text()`.
- The use case computes the embedding when the record is written; if the embedder fails, it saves the record with `embedding` NULL (search falls back to full text).
- Query: `text("... ORDER BY embedding <=> CAST(:target AS vector) LIMIT :limit")` with `target=json.dumps(vector)`.
- e2e: mock what depends on embeddings with `page.route()`.

## 5. Constraints

- **Coverage**, file by file: 80% (statements, branches, functions) on `domain/`, `application/` and `http/schemas/`, 60% elsewhere; a file no test imports fails.
- **Dead code**: no function, class or import nobody uses (vulture); no dependency nobody imports (deptry).
- **One turn**: finish the slice before handing back. The Stop hook runs the checks the changes need, and a half-built slice blocks it.
- **Keep `category`** until every planned slice is built: it is the pattern being copied. Then remove it with § 7 if the subject doesn't need it.
- **Never `git push`.**

## 6. Finish

1. **Pre-review checklist**, on the slice's own files (each one costs a fix loop after the review):
   - Each business rule's test fails on a plausible wrong implementation: apply the mutant (an off-by-one, `<` for `<=`, a dropped rounding), run the file, revert. Run it with a fresh bytecode cache, `PYTHONPYCACHEPREFIX="$(mktemp -d)" uv run pytest <file> -q`: Python matches a cached `.pyc` on the source's size and whole-second mtime, so a same-length mutant written within a second of the last run runs the old code and looks like a survivor.
   - Each mutation invalidates every query key whose data it changes, other modules' included (`apps/web/src/api/query-keys.ts`).
   - Every wire list has a `max_length`; every text field a `max_length`.
   - Free-text fields refuse NUL (`\x00`): PostgreSQL rejects it with a 500 (`pattern=r"^[^\x00]*$"` or a validator).
   - Body limits (`BodyLimits`) are in bytes.
   - No row conversion copied between two adapters: share it in `columns.py`.
   - A closed set stored in the database (a status, a failure reason) has a test pinning the `Literal` to the CHECK.
   - `uv run poe contracts-gen` ran after the last schema change.
2. `uv run poe check`, then `uv run poe e2e`.
3. Check the page in the browser: `uv run poe dev`, then the Playwright MCP on http://127.0.0.1:5173. Stop the servers afterwards (Ctrl+C, then `uv run poe dev-stop`).
4. Summarize in 3 lines: what the slice does, the endpoints and the page, what is left out of the MVP.
5. Propose the review, ready to paste, with short hashes: `/mvp-review <base>..<tip>` (`<tip>` = `git rev-parse --short HEAD`). Earlier slices not reviewed yet: `/mvp-review <first slice's base>..<tip>`. Base lost (compaction): the SessionStart context lists the last commits; the base is the parent of the slice's first commit (`git rev-parse --short "<hash>^"`). Don't start the review: the developer runs it.

## 7. Removing the `category` reference slice

Last, once the planned slices are built, in one commit: `refactor: remove the category reference slice`. About 5 minutes. **Never** search and replace "categor": subject words such as `categorization` must stay.

1. **Database**: remove the `category` table and `category_name_key` from `tables.py`, `uv run poe db-new drop_category` (check that `downgrade` recreates the table, its CHECK and its index), `uv run poe db-migrate`. Never delete `*_create_category.py`: the databases have it recorded.
2. **Delete**: `domain/category/`, `application/category/`, `infrastructure/category/`, `http/routes/categories.py`, `http/schemas/category.py`; the tests `domain/test_category.py`, `application/test_create_category.py`, `application/test_list_categories.py`, `http/test_categories.py`, `integration/test_categories_api.py`, `integration/test_sqlalchemy_category_repository.py`, and in `tests/support/`: `category_builder.py`, `in_memory_category_repository.py`, `test_in_memory_category_repository.py`, `contracts/category_repository_contract.py`; `apps/web/src/features/category/`, `apps/web/tests/features/category/`, `e2e/categories.spec.ts`.
3. **Unwire**: `http/app.py` (the two `AppDependencies` fields and the router), `main.py`, `export_openapi.py`, `tests/support/app_factory.py`; in the web app `client.ts` (+ its test block), `tests/support/in-memory-api.ts`, `query-keys.ts`, the `MODULES` entry in `app.tsx`. Then `uv run poe contracts-gen`.
4. **What leaves with it**: `categories.spec.ts` held the e2e of a failed query reported by the browser (`source: "query"`): give the first module's spec the same test. The 422 problem test and the logs test in `http/test_categories.py` move to the first module's route tests. Shared helpers the remaining modules don't use yet (`fixed_clock`, `sequential_ids`, `truncate_all` via `clean_engine`): use them in the module's tests rather than deleting them.
5. **Docs**: point `CLAUDE.md` ("Reference slice") and `README.md` at the first module built from it. Leave `.claude/skills/llm-feature/templates/example/` as it is: a stand-alone worked example.
6. `uv run poe check` and `uv run poe e2e`. Then `git grep -i categor` shows only subject words and the llm-feature example.
