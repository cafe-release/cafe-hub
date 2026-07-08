"""Viewer process management for cafe-hub."""

from __future__ import annotations

import subprocess
import shlex
import shutil
import socket
import time
import sysconfig
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import requests

from .catalog import Dataset


PopenFactory = Callable[[list[str]], subprocess.Popen]
ReadyChecker = Callable[["ViewerEntry"], bool]
SleepFunc = Callable[[float], None]
PortAvailable = Callable[[int], bool]


@dataclass
class ViewerEntry:
    dataset_id: str
    port: int
    process: subprocess.Popen
    command: list[str]
    started_at: float
    last_access: float

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    def is_running(self) -> bool:
        return self.process.poll() is None

    def touch(self, now: float | None = None) -> None:
        self.last_access = _now(now)

    def terminate(self) -> None:
        if not self.is_running():
            return
        self.process.terminate()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()


class ViewerManager:
    """Start and track per-dataset cellxgene processes."""

    def __init__(
        self,
        cellxgene_cmd: str = "cellxgene",
        start_port: int = 10000,
        expire_seconds: int = 3600,
        popen: PopenFactory | None = None,
        ready_timeout: float = 0,
        ready_checker: ReadyChecker | None = None,
        sleep: SleepFunc = time.sleep,
        port_available: PortAvailable | None = None,
    ) -> None:
        self.cellxgene_cmd = cellxgene_cmd
        self.start_port = start_port
        self.expire_seconds = expire_seconds
        self._popen = popen or self._default_popen
        self.ready_timeout = ready_timeout
        self._ready_checker = ready_checker or self._default_ready_checker
        self._sleep = sleep
        self._port_available = port_available or self._default_port_available
        self._entries: dict[str, ViewerEntry] = {}
        self._next_port = start_port

    def launch(self, dataset: Dataset, now: float | None = None) -> ViewerEntry:
        timestamp = _now(now)
        existing = self._entries.get(dataset.id)
        if existing and existing.is_running():
            existing.touch(timestamp)
            return existing

        port = self._allocate_port()
        command = self.build_command(dataset, port)
        try:
            process = self._popen(command)
        except FileNotFoundError as error:
            raise FileNotFoundError(
                f"cellxgene executable not found: {command[0]}. Install cellxgene or pass --cellxgene with the correct command."
            ) from error
        entry = ViewerEntry(
            dataset_id=dataset.id,
            port=port,
            process=process,
            command=command,
            started_at=timestamp,
            last_access=timestamp,
        )
        self._entries[dataset.id] = entry
        self._wait_until_ready(entry)
        return entry

    def build_command(self, dataset: Dataset, port: int) -> list[str]:
        if dataset.viewer != "cellxgene":
            raise ValueError(f"Unsupported viewer for Stage 1: {dataset.viewer}")
        return self._cellxgene_command_parts() + [
            "launch",
            dataset.file_path,
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]

    def _cellxgene_command_parts(self) -> list[str]:
        parts = shlex.split(self.cellxgene_cmd)
        if len(parts) != 1:
            return parts
        executable = parts[0]
        if Path(executable).parent != Path("."):
            return parts
        found = shutil.which(executable)
        if found:
            return [found]
        scripts_dir = sysconfig.get_path("scripts")
        if scripts_dir:
            candidate = Path(scripts_dir) / executable
            if candidate.is_file():
                return [str(candidate)]
        return parts

    def status(self, dataset_id: str) -> str:
        entry = self._entries.get(dataset_id)
        if not entry or not entry.is_running():
            return "stopped"
        return "running"

    def get(self, dataset_id: str) -> ViewerEntry | None:
        entry = self._entries.get(dataset_id)
        if entry and entry.is_running():
            return entry
        return None

    def prune_idle(self, now: float | None = None) -> list[str]:
        timestamp = _now(now)
        expired = []
        for dataset_id, entry in list(self._entries.items()):
            if not entry.is_running():
                self._entries.pop(dataset_id, None)
                continue
            if timestamp - entry.last_access >= self.expire_seconds:
                entry.terminate()
                self._entries.pop(dataset_id, None)
                expired.append(dataset_id)
        return expired

    def snapshot(self) -> list[dict[str, object]]:
        rows = []
        for entry in self._entries.values():
            rows.append(
                {
                    "dataset_id": entry.dataset_id,
                    "port": entry.port,
                    "url": entry.url,
                    "started_at": entry.started_at,
                    "last_access": entry.last_access,
                    "status": "running" if entry.is_running() else "stopped",
                    "command": entry.command,
                }
            )
        return rows

    def _allocate_port(self) -> int:
        while not self._port_available(self._next_port):
            self._next_port += 1
        port = self._next_port
        self._next_port += 1
        return port

    @staticmethod
    def _default_popen(command: list[str]) -> subprocess.Popen:
        return subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    @staticmethod
    def _default_ready_checker(entry: ViewerEntry) -> bool:
        try:
            response = requests.get(entry.url.rstrip("/") + "/api/v0.2/schema", timeout=2)
            return response.status_code == 200
        except requests.RequestException:
            return False

    @staticmethod
    def _default_port_available(port: int) -> bool:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                sock.bind(("127.0.0.1", port))
        except PermissionError:
            return True
        except OSError:
            return False
        return True

    def _wait_until_ready(self, entry: ViewerEntry) -> None:
        if self.ready_timeout <= 0:
            return
        deadline = time.time() + self.ready_timeout
        while time.time() <= deadline:
            if not entry.is_running():
                raise RuntimeError(f"cellxgene exited before becoming ready on port {entry.port}")
            if self._ready_checker(entry):
                return
            self._sleep(0.25)
        raise TimeoutError(f"cellxgene did not become ready within {self.ready_timeout:g}s on port {entry.port}")


def _now(value: float | None = None) -> float:
    return time.time() if value is None else value
