"""`uv run poe dev`: the API on 3000 (auto-reload) and the web app on 5173. Ctrl+C stops both.

The API logs JSON lines: they are shown here in a readable form, and appended as is to
logs/api.ndjson (gitignored), which `uv run poe llm-usage` reads. Settings come from .env.
If the dev servers outlive this script (a killed terminal), `uv run poe dev-stop` frees the ports.
"""

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import IO, Final

from envfile import environment

ROOT: Final = Path(__file__).resolve().parents[1]
LOG_FILE: Final = ROOT / "logs" / "api.ndjson"
_SKIPPED_FIELDS: Final = frozenset({"time", "level", "event"})


def api_command(port: str) -> list[str]:
    return [
        sys.executable,
        "-m",
        "uvicorn",
        "api.main:create_app",
        "--factory",
        "--reload",
        "--reload-dir",
        "apps/api/src",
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


def _start(command: list[str], env: dict[str, str]) -> subprocess.Popen[str]:
    windows = sys.platform == "win32"
    return subprocess.Popen(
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


def _stop(process: subprocess.Popen[str]) -> None:
    """The whole tree: uvicorn's reloader and its worker, pnpm and Vite."""
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True, check=False
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)
    process.wait(timeout=10)


def main() -> int:
    env = {**environment(), "PYTHONUNBUFFERED": "1", "FORCE_COLOR": "1"}
    LOG_FILE.parent.mkdir(exist_ok=True)
    log_lock = threading.Lock()
    with LOG_FILE.open("a", encoding="utf-8") as log:

        def append(line: str) -> None:
            with log_lock:
                log.write(line + "\n")
                log.flush()

        processes = {"api": _start(api_command(env.get("PORT", "3000")), env)}
        web = web_command()
        if web is not None:
            try:
                processes["web"] = _start(web, env)
            except OSError as error:
                # Never leave the API running on its own: stop it before giving up.
                _stop(processes["api"])
                print(f"[dev] could not start the web app ({error}): is pnpm installed?")
                return 1
        pumps = [
            threading.Thread(
                target=_pump,
                args=(process.stdout, f"[{name}]", append if name == "api" else None),
                daemon=True,
            )
            for name, process in processes.items()
        ]
        for pump in pumps:
            pump.start()
        print(f"[dev] API http://127.0.0.1:{env.get('PORT', '3000')}  web http://127.0.0.1:5173")
        try:
            while all(process.poll() is None for process in processes.values()):
                threading.Event().wait(0.5)
            print("[dev] a server stopped: stopping the other one.", flush=True)
        except KeyboardInterrupt:
            print("[dev] stopping…", flush=True)
        finally:
            for process in processes.values():
                _stop(process)
    return 0


if __name__ == "__main__":
    sys.exit(main())
