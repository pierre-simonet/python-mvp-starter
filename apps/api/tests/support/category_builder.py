from dataclasses import replace
from typing import Any

from api.domain.category.category import Category, CategoryId
from support.fixtures import FIXED_NOW, uuid_n


def a_category(**overrides: Any) -> Category:
    """A valid category; override any field: `a_category(name="Sales", kind="income")`."""
    return replace(
        Category(id=CategoryId(uuid_n(1)), name="Rent", kind="expense", created_at=FIXED_NOW),
        **overrides,
    )
