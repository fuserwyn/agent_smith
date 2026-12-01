"""Server-Sent Events: follow a JSONL trace file and send every complete line."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from agent_smith.service.ui.trace_state import TraceState


class TraceStreamer:
    POLL_SECONDS = 0.25

    def __init__(self, wfile, state: TraceState, fixed: Optional[Path] = None):
        self.wfile, self.state, self.fixed = wfile, state, fixed
        self.pos, self.inode, self.gen = 0, None, state.get()[1]

    def run(self) -> None:
        """Until the client disconnects; `fixed` = always the --trace file (runs started in a terminal)."""
        try:
            while True:
                self._tick()
                time.sleep(self.POLL_SECONDS)
        except (BrokenPipeError, ConnectionResetError):
            return

    def _tick(self) -> None:
        trace_path, cur = (self.fixed, self.gen) if self.fixed else self.state.get()
        if cur != self.gen:  # a run was launched from the UI: follow its trace from the start
            self.pos, self.inode, self.gen = 0, None, cur
            self.wfile.write(b'data: {"type": "__reset"}\n\n')
        if trace_path.exists():
            self._send_new_lines(trace_path)
        else:
            self.wfile.write(b": waiting for trace\n\n")
        self.wfile.flush()

    def _send_new_lines(self, trace_path: Path) -> None:
        st = trace_path.stat()
        if self.inode != st.st_ino or st.st_size < self.pos:  # new or truncated file: start over
            self.pos, self.inode = 0, st.st_ino
        with trace_path.open("r", encoding="utf-8") as fh:
            fh.seek(self.pos)
            while True:
                line = fh.readline()
                if not line or not line.endswith("\n"):
                    break
                self.pos = fh.tell()
                self.wfile.write(f"data: {line.strip()}\n\n".encode())
