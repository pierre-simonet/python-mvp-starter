"""`uv run poe llm-usage [file] [--since=<ISO date>]`: totals the `claude call` log lines that
`uv run poe dev` appends to logs/api.ndjson: calls, outcomes, tokens and estimated cost per model.

The lines hold no prompt or answer (see `/llm-feature`), so nothing sensitive is printed.
Zero cache reads across repeated calls means the system prompt is unstable or too short to cache.
"""

import json
import sys
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Final

DEFAULT_FILE: Final = Path(__file__).resolve().parents[1] / "logs" / "api.ndjson"
EVENT: Final = "claude call"


@dataclass(frozen=True, slots=True)
class ClaudeCall:
    time: str
    model: str
    outcome: str
    duration_ms: float
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float | None
    """None when the model has no listed price."""


@dataclass(slots=True)
class ModelUsage:
    model: str
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_micro_usd: int = 0
    calls_without_cost: int = 0


@dataclass(slots=True)
class Summary:
    calls: int = 0
    outcomes: Counter[str] = field(default_factory=Counter)
    models: dict[str, ModelUsage] = field(default_factory=dict)
    total_duration_ms: float = 0.0
    first: str = ""
    last: str = ""


def _count(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def parse_claude_call(line: str) -> ClaudeCall | None:
    """One JSON log line: the call it records, or None for any other line."""
    if f'"{EVENT}"' not in line:  # cheap filter: the file holds every API log line
        return None
    try:
        entry = json.loads(line)
    except json.JSONDecodeError:
        return None
    if not isinstance(entry, dict) or entry.get("event") != EVENT:
        return None
    call = entry.get("claude")
    if not isinstance(call, dict):
        return None
    cost = call.get("estimated_cost_usd")
    duration = call.get("duration_ms")
    return ClaudeCall(
        time=str(entry.get("time", "")),
        model=str(call.get("served_by") or call.get("model") or "unknown"),
        outcome=str(call.get("outcome", "unknown")),
        duration_ms=float(duration) if isinstance(duration, int | float) else 0.0,
        input_tokens=_count(call.get("input_tokens")),
        output_tokens=_count(call.get("output_tokens")),
        cache_read_tokens=_count(call.get("cache_read_tokens")),
        cache_write_tokens=_count(call.get("cache_write_tokens")),
        cost_usd=float(cost) if isinstance(cost, int | float) else None,
    )


def summarize(calls: Iterable[ClaudeCall], since: str = "") -> Summary:
    summary = Summary()
    for call in calls:
        if since and call.time < since:
            continue
        summary.calls += 1
        summary.outcomes[call.outcome] += 1
        summary.total_duration_ms += call.duration_ms
        summary.first = min(summary.first or call.time, call.time)
        summary.last = max(summary.last, call.time)
        usage = summary.models.setdefault(call.model, ModelUsage(call.model))
        usage.calls += 1
        usage.input_tokens += call.input_tokens
        usage.output_tokens += call.output_tokens
        usage.cache_read_tokens += call.cache_read_tokens
        usage.cache_write_tokens += call.cache_write_tokens
        if call.cost_usd is None:
            usage.calls_without_cost += 1
        else:
            # Integer micro-dollars: a long file sums without float drift.
            usage.cost_micro_usd += round(call.cost_usd * 1_000_000)
    return summary


def format_summary(summary: Summary) -> str:
    if summary.calls == 0:
        return "No Claude call logged yet."
    total_cost = sum(usage.cost_micro_usd for usage in summary.models.values()) / 1_000_000
    lines = [
        f"{summary.calls} Claude call(s) from {summary.first} to {summary.last}",
        "Outcomes: " + ", ".join(f"{name} {n}" for name, n in summary.outcomes.most_common()),
        f"Average duration: {summary.total_duration_ms / summary.calls:.0f} ms",
        f"Estimated cost: ${total_cost:.4f}",
        "",
    ]
    for usage in sorted(summary.models.values(), key=lambda item: -item.cost_micro_usd):
        unpriced = (
            f", {usage.calls_without_cost} without a listed price"
            if usage.calls_without_cost
            else ""
        )
        lines.append(
            f"{usage.model}: {usage.calls} call(s), in {usage.input_tokens}, "
            f"out {usage.output_tokens}, cache read {usage.cache_read_tokens}, "
            f"cache write {usage.cache_write_tokens}, ${usage.cost_micro_usd / 1_000_000:.4f}"
            f"{unpriced}"
        )
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    paths = [arg for arg in argv if not arg.startswith("--")]
    since_args = [arg.removeprefix("--since=") for arg in argv if arg.startswith("--since=")]
    since = ""
    if since_args:
        since = datetime.fromisoformat(since_args[0]).isoformat()
    path = Path(paths[0]) if paths else DEFAULT_FILE
    if not path.exists():
        print(f"{path} not found: run `uv run poe dev`, then use a Claude-backed feature.")
        return 1
    with path.open(encoding="utf-8") as lines:
        calls = (call for line in lines if (call := parse_claude_call(line)) is not None)
        print(format_summary(summarize(calls, since)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
