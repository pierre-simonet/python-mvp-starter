"""`uv run poe dev-stop`: frees the dev and e2e ports (3000, 5173, 3100, 5174).

Stopping `uv run poe dev` (or an interrupted e2e run) can leave the API and Vite running, on
Windows above all. Only our dev servers are stopped (node, python or uv processes), with their
children; anything else listening on a port is reported and left alone. A server run under a
watcher (uvicorn --reload, the dev runner) is stopped through its topmost watcher: killing the
child alone lets the watcher start it again.
"""

import json
import os
import re
import signal
import subprocess
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

DEV_SERVER_PORTS: Final = (3000, 5173, 3100, 5174)

_LISTENING_REMOTE: Final = re.compile(r"^(0\.0\.0\.0|\[::\]):0$")
_SERVER_PROCESS: Final = re.compile(r"^(node|python\d*(\.\d+)?|uv)(\.exe)?$", re.IGNORECASE)
_WATCHER: Final = re.compile(r"uvicorn|vite|--reload|--watch|scripts[\\/]dev\.py|poe\s+dev\b")


@dataclass(frozen=True, slots=True)
class ProcessInfo:
    pid: int
    parent_pid: int
    name: str
    command_line: str


@dataclass(frozen=True, slots=True)
class Listener:
    port: int
    pid: int
    name: str


@dataclass(frozen=True, slots=True)
class StopPlan:
    stop: tuple[Listener, ...]
    skip: tuple[Listener, ...]


def parse_netstat(output: str, ports: Sequence[int]) -> list[tuple[int, int]]:
    """(port, pid) of the listening TCP sockets in `netstat -ano` (Windows). Locale-independent:
    a listening socket is recognized by its empty remote end, not by the word LISTENING."""
    found: list[tuple[int, int]] = []
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0] != "TCP":
            continue
        local, remote, pid = parts[1], parts[2], parts[-1]
        port = local.rsplit(":", 1)[-1]
        if _LISTENING_REMOTE.match(remote) and port.isdigit() and int(port) in ports:
            found.append((int(port), int(pid)))
    return found


def parse_process_json(output: str) -> list[ProcessInfo]:
    """`Get-CimInstance Win32_Process | ConvertTo-Json` (Windows): one object or a list."""
    parsed = json.loads(output) if output.strip() else []
    rows = parsed if isinstance(parsed, list) else [parsed]
    return [
        ProcessInfo(
            pid=row["ProcessId"],
            parent_pid=row["ParentProcessId"],
            name=row.get("Name") or "unknown",
            command_line=row.get("CommandLine") or "",
        )
        for row in rows
        if isinstance(row, dict)
        and isinstance(row.get("ProcessId"), int)
        and isinstance(row.get("ParentProcessId"), int)
    ]


def parse_ps(output: str) -> list[ProcessInfo]:
    """`ps -eo pid=,ppid=,comm=,args=` (macOS, Linux)."""
    found: list[ProcessInfo] = []
    for line in output.splitlines():
        match = re.match(r"^\s*(\d+)\s+(\d+)\s+(\S+)\s*(.*)$", line)
        if match:
            name = match.group(3).rsplit("/", 1)[-1]
            found.append(
                ProcessInfo(int(match.group(1)), int(match.group(2)), name, match.group(4))
            )
    return found


def parse_lsof(output: str, ports: Sequence[int]) -> list[Listener]:
    """`lsof -nP -sTCP:LISTEN -Fpcn` (macOS, Linux): p<pid>, c<command>, n<address> lines."""
    listeners: list[Listener] = []
    pid, name = 0, ""
    for line in output.splitlines():
        field = line[1:]
        if line.startswith("p"):
            pid = int(field)
        elif line.startswith("c"):
            name = field
        elif line.startswith("n"):
            port = field.rsplit(":", 1)[-1]
            if port.isdigit() and int(port) in ports:
                listeners.append(Listener(int(port), pid, name))
    return listeners


def stop_target(pid: int, processes: Sequence[ProcessInfo]) -> int:
    """The process to stop for a listener: its topmost dev-server ancestor, or itself."""
    by_pid = {process.pid: process for process in processes}
    target = pid
    current = by_pid.get(pid)
    parent = by_pid.get(current.parent_pid) if current else None
    seen = {pid}
    while (
        parent is not None
        and parent.pid not in seen
        and _SERVER_PROCESS.match(parent.name)
        and _WATCHER.search(parent.command_line)
    ):
        target = parent.pid
        seen.add(parent.pid)
        parent = by_pid.get(parent.parent_pid)
    return target


def plan_stops(listeners: Sequence[Listener]) -> StopPlan:
    """Stops our dev servers only, once each even when one listens on two ports."""
    unique: dict[int, Listener] = {}
    for listener in listeners:
        unique.setdefault(listener.pid, listener)
    ours = tuple(item for item in unique.values() if _SERVER_PROCESS.match(item.name))
    others = tuple(item for item in unique.values() if not _SERVER_PROCESS.match(item.name))
    return StopPlan(stop=ours, skip=others)


def _run(command: list[str], ok_codes: Sequence[int] = ()) -> str:
    """An empty answer must never read as "the ports are free": any failure other than the
    `ok_codes` (lsof exits with 1 when nothing listens) raises."""
    # Bytes, decoded leniently: netstat prints in the console code page (cp850 on a French
    # Windows), and only the ASCII ports and PIDs matter.
    result = subprocess.run(command, capture_output=True, check=False)
    if result.returncode != 0 and result.returncode not in ok_codes:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"{command[0]} failed: {detail}")
    return result.stdout.decode("utf-8", errors="replace") if result.returncode == 0 else ""


def read_processes() -> list[ProcessInfo]:
    if sys.platform == "win32":
        script = (
            "Get-CimInstance Win32_Process | "
            "Select-Object ProcessId,ParentProcessId,Name,CommandLine | ConvertTo-Json -Compress"
        )
        return parse_process_json(_run(["powershell", "-NoProfile", "-Command", script]))
    return parse_ps(_run(["ps", "-eo", "pid=,ppid=,comm=,args="]))


def find_listeners(processes: Sequence[ProcessInfo]) -> list[Listener]:
    if sys.platform == "win32":
        names = {process.pid: process.name for process in processes}
        return [
            Listener(port, pid, names.get(pid, "unknown"))
            for port, pid in parse_netstat(_run(["netstat", "-ano"]), DEV_SERVER_PORTS)
        ]
    filters = [f"-iTCP:{port}" for port in DEV_SERVER_PORTS]
    return parse_lsof(
        _run(["lsof", "-nP", "-sTCP:LISTEN", "-Fpcn", *filters], [1]), DEV_SERVER_PORTS
    )


def stop(pid: int) -> bool:
    """True when the process is gone or was told to stop."""
    if sys.platform == "win32":
        # /T: the whole tree, the server a watcher runs included.
        result = subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, check=False
        )
        # A process already ended with its tree (Vite under the dev runner) is stopped too.
        return result.returncode == 0 or not _running_on_windows(pid)
    try:
        os.kill(pid, signal.SIGTERM)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return True


def _running_on_windows(pid: int) -> bool:
    listing = subprocess.run(
        ["tasklist", "/FI", f"PID eq {pid}", "/NH", "/FO", "CSV"], capture_output=True, check=False
    ).stdout.decode("utf-8", errors="replace")
    return f'"{pid}"' in listing


def remaining_listeners() -> tuple[Listener, ...]:
    """Servers close their sockets asynchronously: wait a little before judging."""
    remaining: tuple[Listener, ...] = ()
    for _ in range(10):
        remaining = plan_stops(find_listeners(read_processes())).stop
        if not remaining:
            return remaining
        time.sleep(0.3)
    return remaining


def main() -> int:
    processes = read_processes()
    plan = plan_stops(find_listeners(processes))
    stopped: set[int] = set()
    for listener in plan.stop:
        target = stop_target(listener.pid, processes)
        through = "" if target == listener.pid else f" through its watcher (PID {target})"
        if target not in stopped and not stop(target):
            print(f"Could not stop PID {target} (port {listener.port})", file=sys.stderr)
            continue
        stopped.add(target)
        print(f"Stopped {listener.name} (PID {listener.pid}) on port {listener.port}{through}")
    for listener in plan.skip:
        print(f"Left {listener.name} (PID {listener.pid}) on port {listener.port}: not ours")
    if not plan.stop and not plan.skip:
        print(f"Ports {', '.join(map(str, DEV_SERVER_PORTS))} are free.")
        return 0
    remaining = remaining_listeners()
    for listener in remaining:
        print(f"Still listening: PID {listener.pid} on port {listener.port}", file=sys.stderr)
    return 1 if remaining else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(2)
