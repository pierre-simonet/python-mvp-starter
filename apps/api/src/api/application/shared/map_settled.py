"""Runs a task over items with at most `limit` in flight; a failed task never stops the others.

Results come back in the order of the items. With `stop_when`, the first value that matches (a
dependency reported down, say) stops the batch: no new item starts, calls in flight finish, and
the items never started are `Skipped`.

Shipped for Claude-backed batch features (`/llm-feature`): 3 to 5 calls in flight, stopping on
`llm_unavailable`. Each worker runs in a copy of the caller's context, so the request's logger
and request ID follow the calls into the adapters.
"""

import contextvars
import threading
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Fulfilled[R]:
    value: R


@dataclass(frozen=True, slots=True)
class Rejected:
    reason: Exception


@dataclass(frozen=True, slots=True)
class Skipped:
    pass


type Settled[R] = Fulfilled[R] | Rejected | Skipped


def map_settled[T, R](
    items: Sequence[T],
    limit: int,
    task: Callable[[T], R],
    *,
    stop_when: Callable[[R], bool] | None = None,
) -> tuple[Settled[R], ...]:
    # bool is an int: True is a caller bug, not "one at a time".
    if isinstance(limit, bool) or limit < 1:
        raise ValueError(f"map_settled: limit must be a positive integer, got {limit!r}")
    results: list[Settled[R]] = [Skipped() for _ in items]
    lock = threading.Lock()
    queue: Iterator[tuple[int, T]] = iter(enumerate(items))
    state = _State()

    def next_item() -> tuple[int, T] | None:
        with lock:
            if state.stopped:
                return None
            return next(queue, None)

    def worker() -> None:
        while (entry := next_item()) is not None:
            index, item = entry
            try:
                value = task(item)
            except Exception as error:  # noqa: BLE001 - collected as a result, like allSettled
                results[index] = Rejected(error)
                continue
            results[index] = Fulfilled(value)
            if stop_when is None:
                continue
            try:
                matched = stop_when(value)
            except Exception as error:  # noqa: BLE001 - re-raised once the calls in flight end
                with lock:
                    state.stopped = True
                    state.predicate_failure = state.predicate_failure or error
                return
            if matched:
                with lock:
                    state.stopped = True

    workers = min(limit, max(1, len(items)))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(contextvars.copy_context().run, worker) for _ in range(workers)]
    for future in futures:
        future.result()
    if state.predicate_failure is not None:
        raise state.predicate_failure
    return tuple(results)


class _State:
    """Shared by the workers, always read and written under the lock."""

    def __init__(self) -> None:
        self.stopped = False
        self.predicate_failure: Exception | None = None
