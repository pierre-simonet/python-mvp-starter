from collections.abc import Generator

import pytest
from sqlalchemy import Engine
from support.database import create_test_engine, prepare, truncate_all


@pytest.fixture(scope="session")
def engine() -> Generator[Engine]:
    """The app_test database, migrated once per session."""
    engine = create_test_engine()
    prepare(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def clean_engine(engine: Engine) -> Engine:
    truncate_all(engine)
    return engine
