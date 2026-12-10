import threading

import pytest

from api.application.shared.map_settled import Fulfilled, Rejected, Skipped, map_settled


def test_runs_at_most_limit_tasks_at_once_and_uses_that_many() -> None:
    lock = threading.Lock()
    both_running = threading.Barrier(2, timeout=5)
    active = 0
    busiest = 0

    def task(item: int) -> int:
        nonlocal active, busiest
        with lock:
            active += 1
            busiest = max(busiest, active)
        if item <= 2:
            both_running.wait()  # the first two run together, or this times out
        with lock:
            active -= 1
        return item

    map_settled([1, 2, 3, 4, 5], 2, task)

    assert busiest == 2


def test_returns_every_result_in_the_order_of_the_items_a_failure_included() -> None:
    failure = RuntimeError("boom")

    def task(item: str) -> str:
        if item == "b":
            raise failure
        return item.upper()

    results = map_settled(["a", "b", "c"], 2, task)

    assert results == (Fulfilled("A"), Rejected(failure), Fulfilled("C"))


def test_returns_nothing_for_no_items() -> None:
    assert map_settled([], 3, lambda item: item) == ()


@pytest.mark.parametrize("limit", [0, -1, True])
def test_rejects_a_limit_that_is_not_a_positive_integer(limit: int) -> None:
    with pytest.raises(ValueError, match="limit must be a positive integer"):
        map_settled([1], limit, lambda item: item)


def test_starts_no_new_item_once_a_value_matches_and_skips_the_rest() -> None:
    started: list[int] = []

    def task(item: int) -> int:
        started.append(item)
        return item

    results = map_settled([1, 2, 3, 4], 1, task, stop_when=lambda value: value == 2)

    assert started == [1, 2]
    assert results == (Fulfilled(1), Fulfilled(2), Skipped(), Skipped())


def test_lets_the_calls_in_flight_finish_after_a_stop() -> None:
    release_second = threading.Event()
    started: list[int] = []
    lock = threading.Lock()

    def task(item: int) -> str:
        with lock:
            started.append(item)
        if item == 1:
            return "down"
        release_second.wait(timeout=5)
        return "ok"

    def stop_when(value: str) -> bool:
        if value == "down":
            release_second.set()
            return True
        return False

    results = map_settled([2, 1, 3, 4], 2, task, stop_when=stop_when)

    assert sorted(started) == [1, 2]
    assert results == (Fulfilled("ok"), Fulfilled("down"), Skipped(), Skipped())


def test_stops_and_reraises_when_stop_when_itself_fails() -> None:
    started: list[int] = []
    bug = RuntimeError("stop_when bug")

    def task(item: int) -> int:
        started.append(item)
        return item

    def stop_when(_value: int) -> bool:
        raise bug

    with pytest.raises(RuntimeError) as raised:
        map_settled([1, 2, 3], 1, task, stop_when=stop_when)

    assert raised.value is bug
    assert started == [1]


def test_does_not_stop_on_a_failure_only_on_a_matching_value() -> None:
    failure = RuntimeError("boom")

    def task(item: str) -> str:
        if item == "a":
            raise failure
        return item

    results = map_settled(["a", "b", "c"], 1, task, stop_when=lambda _value: True)

    assert results == (Rejected(failure), Fulfilled("b"), Skipped())
