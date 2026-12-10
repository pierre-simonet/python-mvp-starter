"""Expected business errors are returned as values, never raised.

A use case returns `Ok(value)` or `Err(error)`; the caller handles both with `match`:

    match result:
        case Ok(value=category): ...
        case Err(error=error): ...
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Ok[T]:
    value: T


@dataclass(frozen=True, slots=True)
class Err[E]:
    error: E


type Result[T, E] = Ok[T] | Err[E]
