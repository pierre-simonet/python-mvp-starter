---
paths:
  - "apps/api/src/api/infrastructure/db/**"
---

# Schema and migrations (SQLAlchemy Core + Alembic)

- Change `tables.py` first, then `uv run poe db-new <snake_case_name>`: Alembic compares it with the dev database and writes the migration.
- **Read and fix the generated migration**: autogenerate misses CHECK constraints, server defaults it can't compare, and renames (it writes drop + add). Expression indexes (`lower(name)`) are written with `sa.literal_column("lower(name)")`.
- A migration is frozen in time: it never imports `tables.py` or the domain.
- Always write `downgrade`, the exact reverse of `upgrade`. **Never edit an applied migration**: write a new one.
- Types: `Text` + CHECK rather than a PostgreSQL enum; `DateTime(timezone=True)`; `Uuid` with `server_default=text("uuidv7()")`; money as `BigInteger` minor units + `CHAR(3)` currency, with `CHECK ((x_minor IS NULL) = (x_currency IS NULL))` when optional.
- Name constraints through the metadata's naming convention (`name="kind"` → `category_kind_check`).
- Index every foreign key column. A case-insensitive lookup gets its expression index.
- Extensions already enabled: `vector` (pgvector), `pg_trgm`.
- Then `uv run poe db-migrate`. The integration tests check that `tables.py` and the migrations agree (`alembic check`) and that every migration rolls back and reapplies.
