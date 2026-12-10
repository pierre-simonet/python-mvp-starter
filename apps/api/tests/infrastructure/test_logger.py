import pytest
from support.memory_logger import memory_logger

from api.infrastructure.system.logger import REDACTED


class CheckViolationError(Exception):
    """A PostgreSQL error as psycopg raises it: DETAIL quotes the failing row."""

    sqlstate = "23514"


def database_error() -> CheckViolationError:
    return CheckViolationError(
        'new row for relation "person" violates check constraint "person_name_check"\n'
        "DETAIL:  Failing row contains (0190a6f1, Jane Doe, jane.doe@example.com)."
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"headers": {"cookie": "session=secret-2", "x-api-key": "secret-3"}},
        {"config": {"api_key": "secret-4"}},
        {"authorization": "Bearer secret-5", "password": "secret-6"},
        {"calls": [{"token": "secret-7"}]},
    ],
)
def test_redacts_a_secret_wherever_it_is(fields: dict[str, object]) -> None:
    logger, lines = memory_logger()

    logger.info("event", **fields)

    assert "secret" not in str(lines)
    assert REDACTED in str(lines)


def test_keeps_the_code_and_first_line_of_a_database_error_never_the_row() -> None:
    logger, lines = memory_logger()

    try:
        raise database_error()
    except CheckViolationError:
        logger.exception("creation crashed")

    error = lines[0]["error"]
    assert error["type"] == "CheckViolationError"
    assert error["code"] == "23514"
    assert error["message"].startswith("new row for relation")
    assert error["stack"]
    assert "Jane" not in str(lines)


def test_hides_the_row_of_a_database_error_found_as_a_cause() -> None:
    logger, lines = memory_logger()

    wrapped: RuntimeError | None = None
    try:
        try:
            raise database_error()
        except CheckViolationError as cause:
            raise RuntimeError("The creation crashed") from cause
    except RuntimeError as error:
        wrapped = error

    logger.error("creation crashed", exc_info=wrapped)

    assert lines[0]["error"]["cause"]["code"] == "23514"
    assert "Jane" not in str(lines)


def test_filters_out_the_levels_below_the_configured_one() -> None:
    logger, lines = memory_logger()

    logger.debug("noise")
    logger.info("signal")

    assert [line["event"] for line in lines] == ["signal"]
