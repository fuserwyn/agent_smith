"""The trace file followed by the UI's /events stream."""

from __future__ import annotations

import threading
from pathlib import Path


class TraceState:
    """The trace file followed by /events; switched to the run launched from the UI."""

    def __init__(self, path: Path):
        self._lock = threading.Lock()
        self.path, self.gen = path, 0

    def set(self, path: Path) -> None:
        with self._lock:
            self.path, self.gen = Path(path).resolve(), self.gen + 1

    def get(self):
        with self._lock:
            return self.path, self.gen
