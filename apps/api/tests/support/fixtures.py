"""Deterministic clock and IDs shared by every module's tests: no test depends on another
module's builder."""

from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

FIXED_NOW = datetime(2026, 1, 15, 9, 30, tzinfo=UTC)


def fixed_clock() -> datetime:
    return FIXED_NOW


def sequential_ids() -> Callable[[], UUID]:
    """0190a6f1-0000-7000-8000-00000000000N, N = 1, 2, 3…"""
    counter = 0

    def next_id() -> UUID:
        nonlocal counter
        counter += 1
        return UUID(f"0190a6f1-0000-7000-8000-{counter:012d}")

    return next_id


def uuid_n(n: int) -> UUID:
    """The N-th ID `sequential_ids()` returns, to write expectations."""
    return UUID(f"0190a6f1-0000-7000-8000-{n:012d}")
