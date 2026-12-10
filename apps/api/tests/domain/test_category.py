from typing import Literal

import pytest
from support.fixtures import FIXED_NOW, uuid_n

from api.domain.category.category import (
    CATEGORY_NAME_MAX_LENGTH,
    Category,
    CategoryId,
    InvalidName,
    create_category,
    is_category_kind,
)
from api.domain.shared.result import Err, Ok

ID = CategoryId(uuid_n(1))


def test_creates_a_category_with_a_trimmed_name() -> None:
    result = create_category(id=ID, name="  Salaries ", kind="expense", created_at=FIXED_NOW)

    assert result == Ok(Category(id=ID, name="Salaries", kind="expense", created_at=FIXED_NOW))


@pytest.mark.parametrize(
    ("name", "reason"),
    [("", "empty"), ("   ", "empty"), ("x" * (CATEGORY_NAME_MAX_LENGTH + 1), "too_long")],
)
def test_rejects_an_invalid_name(name: str, reason: Literal["empty", "too_long"]) -> None:
    result = create_category(id=ID, name=name, kind="income", created_at=FIXED_NOW)

    assert result == Err(InvalidName(reason=reason))


def test_accepts_a_name_of_maximum_length() -> None:
    name = "x" * CATEGORY_NAME_MAX_LENGTH

    result = create_category(id=ID, name=name, kind="income", created_at=FIXED_NOW)

    assert isinstance(result, Ok)


@pytest.mark.parametrize(
    ("raw", "expected"), [("income", True), ("expense", True), ("other", False)]
)
def test_recognizes_a_category_kind(raw: str, expected: bool) -> None:
    assert is_category_kind(raw) is expected
