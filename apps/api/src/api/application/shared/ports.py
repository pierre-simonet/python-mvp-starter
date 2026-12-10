"""Cross-cutting ports, injected so use cases stay deterministic in tests."""

from collections.abc import Callable
from datetime import datetime
from uuid import UUID

type Clock = Callable[[], datetime]
"""The current time, timezone-aware (UTC)."""

type IdGenerator = Callable[[], UUID]
