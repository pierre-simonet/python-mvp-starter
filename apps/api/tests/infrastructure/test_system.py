from datetime import UTC, datetime, timedelta

from api.infrastructure.system.system import system_clock, uuid_generator


def test_the_clock_returns_the_current_time_in_utc() -> None:
    now = system_clock()

    assert now.tzinfo is UTC
    assert abs(datetime.now(UTC) - now) < timedelta(seconds=5)


def test_the_generator_returns_a_version_7_uuid() -> None:
    assert uuid_generator().version == 7


def test_the_generator_returns_time_ordered_ids() -> None:
    first = uuid_generator()

    second = uuid_generator()

    assert second > first
