"""create category

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-10 12:01:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "category",
        sa.Column("id", sa.Uuid(), server_default=sa.text("uuidv7()"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("kind IN ('income', 'expense')", name=op.f("category_kind_check")),
        sa.PrimaryKeyConstraint("id", name=op.f("category_pkey")),
    )
    op.create_index(
        "category_name_key", "category", [sa.literal_column("lower(name)")], unique=True
    )


def downgrade() -> None:
    op.drop_index("category_name_key", table_name="category")
    op.drop_table("category")
