from alembic.util.exc import CommandError

from support.database import explain_migration_error


def test_points_to_another_projects_postgresql_on_an_unknown_revision() -> None:
    original = CommandError("Can't locate revision identified by '4f2a9c1b'")

    explained = explain_migration_error(original, "postgresql://app:***@127.0.0.1:5432/app_test")

    assert isinstance(explained, RuntimeError)
    assert "127.0.0.1:5432 is probably another project's PostgreSQL" in str(explained)


def test_returns_any_other_error_unchanged() -> None:
    original = CommandError('relation "category" already exists')

    assert explain_migration_error(original, "postgresql://x@h:1/db") is original
