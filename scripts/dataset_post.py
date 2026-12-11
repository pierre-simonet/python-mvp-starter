"""`uv run poe dataset-post <file.json> <route>`, the route as `/api/<modules>/import` or, from
Git Bash, `api/<modules>/import` (it rewrites a leading `/` into a Windows path): posts a JSON
array of records, as
`{"records": [...]}`, to an import route of the running API (API_URL, default
http://127.0.0.1:3000), and prints the counts it answers (`inserted`, `skipped`…).

The API validates the records; this script only checks that the file holds a JSON array. Running
it again is safe when the route skips the keys it already stores (`/slice`, "Import a data file").
"""

import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Final
from urllib.parse import urlsplit

TIMEOUT_SECONDS: Final = 30.0
# A path of the API only: no dots (`..`), no query, no other host.
ROUTE_PATTERN: Final = re.compile(r"/api/[a-z0-9][a-z0-9/-]*")
# Git Bash rewrites an argument starting with `/` into a Windows path before Python sees it:
# `/api/x/import` arrives as `C:/Program Files/Git/api/x/import`.
GIT_BASH_PATH: Final = re.compile(r"[A-Za-z]:[\\/]")
# Datasets often hold personal data: plain http only to this machine.
LOOPBACK_HOSTS: Final = frozenset({"127.0.0.1", "localhost", "::1"})


@dataclass(frozen=True, slots=True)
class Refused:
    status: int
    title: str
    detail: str | None
    request_id: str | None


def route_path(argument: str) -> str:
    """The route with its leading slash: `api/x/import` and `/api/x/import` are the same route."""
    return "/" + argument.removeprefix("/")


def check_route(argument: str) -> str | None:
    """Why the route argument is refused, or None."""
    if GIT_BASH_PATH.match(argument):
        return (
            "Git Bash turned the route into a Windows path: write it without the leading slash "
            "(api/<modules>/import) or prefix the command with MSYS_NO_PATHCONV=1"
        )
    if not ROUTE_PATTERN.fullmatch(route_path(argument)):
        return "expected /api/<modules>/import"
    return None


def check_api_url(api_url: str) -> str | None:
    """Why API_URL is refused, or None."""
    parts = urlsplit(api_url)
    if parts.scheme not in {"http", "https"} or not parts.hostname:
        return "expected an http or https URL"
    if parts.scheme == "http" and parts.hostname not in LOOPBACK_HOSTS:
        return "plain http only to this machine, use https"
    return None


def read_records(path: Path) -> list[object] | str:
    """The records, or why the file is refused."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return f"{path} not found"
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        return f"not valid JSON ({error})"
    if not isinstance(data, list):
        return "expected a JSON array of records"
    return data


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args: object, **_kwargs: object) -> None:
        # A redirect could send the records elsewhere: refuse it.
        return None


def post(api_url: str, route: str, records: list[object]) -> dict[str, object] | Refused:
    request = urllib.request.Request(  # noqa: S310 - the scheme is checked by check_api_url
        api_url.rstrip("/") + route,
        data=json.dumps({"records": records}).encode("utf-8"),
        headers={"content-type": "application/json", "accept": "application/json"},
        method="POST",
    )
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            body = json.loads(response.read() or b"{}")
            return body if isinstance(body, dict) else {}
    except urllib.error.HTTPError as error:
        try:
            problem = json.loads(error.read() or b"{}")
        except json.JSONDecodeError:
            problem = {}
        return Refused(
            status=error.code,
            title=str(problem.get("title", error.reason)),
            detail=problem.get("detail"),
            request_id=problem.get("requestId"),
        )


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    file, route = Path(argv[0]), route_path(argv[1])
    api_url = os.environ.get("API_URL", "http://127.0.0.1:3000")
    for problem in (check_route(argv[1]), check_api_url(api_url)):
        if problem is not None:
            print(problem, file=sys.stderr)
            return 2
    records = read_records(file)
    if isinstance(records, str):
        print(records, file=sys.stderr)
        return 2
    try:
        answer = post(api_url, route, records)
    except (urllib.error.URLError, TimeoutError) as error:
        print(f"{api_url} unreachable ({error}): is `uv run poe dev` running?", file=sys.stderr)
        return 1
    if isinstance(answer, Refused):
        reference = f" (reference {answer.request_id})" if answer.request_id else ""
        detail = f": {answer.detail}" if answer.detail else ""
        print(f"Refused, HTTP {answer.status} {answer.title}{detail}{reference}", file=sys.stderr)
        return 1
    counts = ", ".join(f"{key} {value}" for key, value in answer.items() if isinstance(value, int))
    print(f"Posted {len(records)} record(s) to {route}: {counts or 'no counts returned'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
