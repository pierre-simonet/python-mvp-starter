import uuid
from datetime import UTC, datetime


def system_clock() -> datetime:
    return datetime.now(UTC)


def uuid_generator() -> uuid.UUID:
    """UUID v7: time-ordered, so new rows land at the end of the primary key index."""
    return uuid.uuid7()
