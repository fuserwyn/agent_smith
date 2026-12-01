"""Host-side RSS watchdog of the worker while a code block runs."""

from __future__ import annotations

import threading
from typing import Callable

from agent_smith.service.sandbox.process_memory import ProcessMemory


class MemoryWatchdog:
    """Kills the worker when its resident memory exceeds the limit (tool calls excluded: MCP work is not the code's)."""

    def __init__(self, pid: int, limit_kb: int, kill: Callable[[], None]):
        self.pid = pid
        self.limit_kb = limit_kb
        self.kill = kill
        self.exceeded = threading.Event()
        self.in_tool = threading.Event()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._watch, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def _watch(self) -> None:
        while not self._stop.wait(0.1):
            if not self.in_tool.is_set() and ProcessMemory.rss_kb(self.pid) > self.limit_kb:
                self.exceeded.set()
                self.kill()
                return
