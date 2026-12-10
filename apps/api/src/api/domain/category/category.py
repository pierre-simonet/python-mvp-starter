"""Reference slice: a cash flow category (income or expense).

This module shows the pattern to copy: an immutable record, a branded identifier, a closed set,
an error type per rule, and a validating factory that returns a `Result`.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Final, Literal, NewType, TypeIs
from uuid import UUID

from api.domain.shared.result import Err, Ok, Result

type CategoryKind = Literal["income", "expense"]
CATEGORY_KINDS: Final[tuple[CategoryKind, ...]] = ("income", "expense")

CATEGORY_NAME_MAX_LENGTH: Final = 80

CategoryId = NewType("CategoryId", UUID)


@dataclass(frozen=True, slots=True, kw_only=True)
class Category:
    id: CategoryId
    name: str
    kind: CategoryKind
    created_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class InvalidName:
    reason: Literal["empty", "too_long"]


type CategoryError = InvalidName


def is_category_kind(raw: str) -> TypeIs[CategoryKind]:
    return raw in CATEGORY_KINDS


def create_category(
    *, id: CategoryId, name: str, kind: CategoryKind, created_at: datetime
) -> Result[Category, CategoryError]:
    trimmed = name.strip()
    if not trimmed:
        return Err(InvalidName(reason="empty"))
    if len(trimmed) > CATEGORY_NAME_MAX_LENGTH:
        return Err(InvalidName(reason="too_long"))
    return Ok(Category(id=id, name=trimmed, kind=kind, created_at=created_at))
