import pytest

from api.config import Config, ConfigError, load_config

DATABASE_URL = "postgresql://app:app@127.0.0.1:5432/app"


def test_applies_the_defaults() -> None:
    assert load_config({"DATABASE_URL": DATABASE_URL}) == Config(
        database_url=DATABASE_URL, port=3000, host="127.0.0.1", log_level="info"
    )


def test_converts_the_port_to_a_number() -> None:
    assert load_config({"DATABASE_URL": DATABASE_URL, "PORT": "4000"}).port == 4000


def test_names_the_invalid_variables_without_their_values() -> None:
    with pytest.raises(ConfigError) as raised:
        load_config({"DATABASE_URL": "mysql://secret@host/db", "PORT": "abc"})

    assert "DATABASE_URL, PORT" in str(raised.value)
    assert "secret" not in str(raised.value)
    assert raised.value.__cause__ is None


def test_requires_the_database_url() -> None:
    with pytest.raises(ConfigError, match="DATABASE_URL"):
        load_config({})
