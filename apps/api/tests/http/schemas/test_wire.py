from datetime import UTC, datetime, timedelta, timezone

from api.http.schemas.wire import UtcDatetime, WireModel


class _Stamped(WireModel):
    created_at: UtcDatetime


NEW_YORK_WINTER = timezone(timedelta(hours=-5))


def test_serializes_a_datetime_read_in_another_time_zone_as_utc() -> None:
    # PostgreSQL returns timestamptz in the session time zone; the web's zod accepts only `Z`.
    stamped = _Stamped(created_at=datetime(2026, 1, 15, 4, 30, tzinfo=NEW_YORK_WINTER))

    assert stamped.model_dump(mode="json") == {"createdAt": "2026-01-15T09:30:00Z"}


def test_keeps_the_same_instant() -> None:
    instant = datetime(2026, 1, 15, 4, 30, tzinfo=NEW_YORK_WINTER)

    assert _Stamped(created_at=instant).created_at == instant.astimezone(UTC)


def test_publishes_a_plain_date_time_format_in_the_contract() -> None:
    schema = _Stamped.model_json_schema()["properties"]["createdAt"]

    assert schema == {"format": "date-time", "title": "Createdat", "type": "string"}
