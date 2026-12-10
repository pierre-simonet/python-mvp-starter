import json
from typing import Any

from api.infrastructure.system.logger import Log, create_logger


def memory_logger() -> tuple[Log, list[dict[str, Any]]]:
    """The real logger (same processors, same redaction), writing its JSON lines to a list."""
    lines: list[dict[str, Any]] = []
    logger = create_logger(level="info", write=lambda line: lines.append(json.loads(line)))
    return logger, lines
