from dataclasses import dataclass

from sqlalchemy import Engine, Row, func, select
from sqlalchemy.dialects.postgresql import insert

from api.application.category.category_repository import AddCategoryOutcome
from api.domain.category.category import Category, CategoryId, is_category_kind
from api.infrastructure.db.tables import category as category_table


@dataclass(frozen=True, slots=True)
class SqlAlchemyCategoryRepository:
    engine: Engine

    def add(self, category: Category) -> AddCategoryOutcome:
        # ON CONFLICT on the lower(name) unique index only: the database decides, with no race
        # between a prior check and the insert. Any other conflict (a duplicate id) is a bug
        # and raises. RETURNING tells the two cases apart: SQLAlchemy 2.1 leaves `rowcount` at -1
        # for an INSERT.
        statement = (
            insert(category_table)
            .values(
                id=category.id,
                name=category.name,
                kind=category.kind,
                created_at=category.created_at,
            )
            .on_conflict_do_nothing(index_elements=[func.lower(category_table.c.name)])
            .returning(category_table.c.id)
        )
        with self.engine.begin() as connection:
            inserted = connection.execute(statement).first()
        return "name_taken" if inserted is None else "added"

    def list_recent(self, *, limit: int) -> tuple[Category, ...]:
        statement = (
            select(category_table)
            .order_by(category_table.c.created_at.desc(), category_table.c.id)
            .limit(limit)
        )
        with self.engine.connect() as connection:
            return tuple(_to_category(row) for row in connection.execute(statement))


def _to_category(row: Row) -> Category:
    kind = row.kind
    if not is_category_kind(kind):
        raise ValueError(f"Category {row.id}: unknown kind in the database ({kind!r}).")
    return Category(id=CategoryId(row.id), name=row.name, kind=kind, created_at=row.created_at)
