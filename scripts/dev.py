"""`uv run poe dev`: the API on 3000 and the web app on 5173. Ctrl+C stops both.

The API restarts when a Python file under apps/api/src changes. This script restarts it, not
uvicorn's `--reload`: on Windows, uvicorn stops its old worker with a console Ctrl+C that never
reaches it here, so the reloader waited forever and the old code kept answering. An API that
crashes at startup (a syntax error) leaves the web app running; the next save restarts it.

The API logs JSON lines: they are shown here in a readable form, and appended as is to
logs/api.ndjson (gitignored), which `uv run poe llm-usage` reads. Settings come from .env.
If the dev servers outlive this script (a killed terminal), `uv run poe dev-stop` frees the ports.
"""

import importlib.util
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import IO, Final

from envfile import environment

ROOT: Final = Path(__file__).resolve().parents[1]
LOG_FILE: Final = ROOT / "logs" / "api.ndjson"
API_SOURCES: Final = ROOT / "apps" / "api" / "src"
POLL_SECONDS: Final = 0.5
_SKIPPED_FIELDS: Final = frozenset({"time", "level", "event"})

type SourceState = Mapping[Path, tuple[int, int]]
"""(modification time in ns, size) of each Python file the API is built from."""


def api_command(port: str) -> list[str]:
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "api.main:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        port,
        "--no-access-log",
        "--log-level",
        "warning",
    ]


def web_command(root: Path = ROOT) -> list[str] | None:
    if not (root / "apps" / "web" / "package.json").exists():
        return None
    # Resolved through PATH: on Windows pnpm is a .cmd shim that CreateProcess won't find by name.
    return [shutil.which("pnpm") or "pnpm", "--filter", "web", "dev"]


def source_state(folder: Path = API_SOURCES) -> SourceState:
    state: dict[Path, tuple[int, int]] = {}
    for path in folder.rglob("*.py"):
        try:
            stat = path.stat()
        except FileNotFoundError:  # deleted between the listing and the stat
            continue
        # The size too: two writes in the same clock tick can leave the time unchanged.
        state[path] = (stat.st_mtime_ns, stat.st_size)
    return state


def changed_files(before: SourceState, after: SourceState) -> list[Path]:
    """Files added, removed or modified between two states, sorted."""
    return sorted(
        path for path in before.keys() | after.keys() if before.get(path) != after.get(path)
    )


def drop_bytecode(paths: Iterable[Path]) -> None:
    """Deletes the cached `.pyc` of each changed file. The restarted API would trust one whose
    source kept its size and whole-second mtime: a quick same-length edit would run old code."""
    for path in paths:
        Path(importlib.util.cache_from_source(str(path))).unlink(missing_ok=True)


def readable(line: str) -> str:
    """`09:30:00 info  category created  category_id=… kind=income` from a JSON log line."""
    try:
        event = json.loads(line)
    except json.JSONDecodeError:
        return line
    if not isinstance(event, dict):
        return line
    time = str(event.get("time", ""))[11:19]
    fields = "  ".join(
        f"{key}={json.dumps(value) if isinstance(value, dict | list) else value}"
        for key, value in event.items()
        if key not in _SKIPPED_FIELDS
    )
    return f"{time} {event.get('level', ''):<7} {event.get('event', '')}  {fields}".rstrip()


def _pump(stream: IO[str], prefix: str, on_json: Callable[[str], None] | None) -> None:
    for raw in stream:
        line = raw.rstrip("\n")
        if on_json is not None and line.startswith("{"):
            on_json(line)
            line = readable(line)
        print(f"{prefix} {line}", flush=True)


def _start(
    command: list[str], env: dict[str, str], prefix: str, on_json: Callable[[str], None] | None
) -> subprocess.Popen[str]:
    """Starts a server and shows its output until it exits."""
    windows = sys.platform == "win32"
    process = subprocess.Popen(
        command,
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if windows else 0,
        start_new_session=not windows,
    )
    threading.Thread(target=_pump, args=(process.stdout, prefix, on_json), daemon=True).start()
    return process


def _stop(process: subprocess.Popen[str] | None) -> None:
    """The whole tree: the API (and the venv launcher in front of it), pnpm and Vite."""
    if process is None or process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)
    process.wait(timeout=10)


def _names(paths: list[Path]) -> str:
    return ", ".join(path.relative_to(ROOT).as_posix() for path in paths)


def main() -> int:
    env = {**environment(), "PYTHONUNBUFFERED": "1", "FORCE_COLOR": "1"}
    port = env.get("PORT", "3000")
    LOG_FILE.parent.mkdir(exist_ok=True)
    log_lock = threading.Lock()
    pause = threading.Event()
    with LOG_FILE.open("a", encoding="utf-8") as log:

        def append(line: str) -> None:
            with log_lock:
                log.write(line + "\n")
                log.flush()

        state = source_state()
        api = _start(api_command(port), env, "[api]", append)
        web = None
        command = web_command()
        if command is not None:
            try:
                web = _start(command, env, "[web]", None)
            except OSError as error:
                # Never leave the API running on its own: stop it before giving up.
                _stop(api)
                print(f"[dev] could not start the web app ({error}): is pnpm installed?")
                return 1
        print(f"[dev] API http://127.0.0.1:{port}  web http://127.0.0.1:5173")
        api_exit_shown = False
        try:
            while web is None or web.poll() is None:
                pause.wait(POLL_SECONDS)
                if changed_files(state, source_state()):
                    pause.wait(POLL_SECONDS)  # an edit and the formatter's rewrite: one restart
                    current = source_state()
                    changes, state = changed_files(state, current), current
                    print(f"[dev] {_names(changes)} changed: restarting the API", flush=True)
                    _stop(api)
                    drop_bytecode(changes)
                    api = _start(api_command(port), env, "[api]", append)
                    api_exit_shown = False
                elif api.poll() is not None and not api_exit_shown:
                    print(f"[dev] the API exited ({api.returncode}): save a file to restart it.")
                    api_exit_shown = True
            print("[dev] the web app stopped: stopping the API.", flush=True)
        except KeyboardInterrupt:
            print("[dev] stopping…", flush=True)
        finally:
            _stop(api)
            _stop(web)
    return 0


if __name__ == "__main__":
    sys.exit(main())
