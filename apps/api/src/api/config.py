"""Configuration read once at startup from the environment, validated. Never logged as is."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from api.infrastructure.system.logger import LogLevel


@dataclass(frozen=True, slots=True, kw_only=True)
class Config:
    database_url: str
    port: int
    host: str
    log_level: LogLevel


class ConfigError(Exception):
    pass


class _Env(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    DATABASE_URL: str
    PORT: Annotated[int, Field(ge=1, le=65_535)] = 3000
    HOST: str = "127.0.0.1"
    LOG_LEVEL: LogLevel = "info"

    @field_validator("DATABASE_URL")
    @classmethod
    def _postgres_url(cls, value: str) -> str:
        if not value.startswith(("postgresql://", "postgres://")):
            raise ValueError("expected a postgresql:// URL")
        return value


def load_config(env: Mapping[str, str]) -> Config:
    """`env` is passed in (`os.environ` in main.py), so tests never touch the process's."""
    try:
        parsed = _Env.model_validate(dict(env))
    except ValidationError as error:
        names = ", ".join(sorted({str(issue["loc"][0]) for issue in error.errors()}))
        # `from None`: the validation error quotes the values, and a value can be a secret.
        raise ConfigError(
            f"Invalid configuration: {names}. Check the .env at the repo root."
        ) from None
    return Config(
        database_url=parsed.DATABASE_URL,
        port=parsed.PORT,
        host=parsed.HOST,
        log_level=parsed.LOG_LEVEL,
    )
