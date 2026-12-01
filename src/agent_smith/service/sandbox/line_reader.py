"""Non-blocking line reader over a pipe with deadlines."""

from __future__ import annotations

import os
import selectors
import time
from typing import Optional


class LineReader:
    """Non-blocking line reader over a pipe with deadlines."""

    def __init__(self, stream):
        self.fd = stream.fileno()
        self.buf = b""
        self.sel = selectors.DefaultSelector()
        self.sel.register(self.fd, selectors.EVENT_READ)

    def readline(self, timeout: Optional[float]) -> Optional[str]:
        """Return a line, ``None`` on timeout; raises EOFError when the pipe closes."""
        end = None if timeout is None else time.monotonic() + max(0.0, timeout)
        while b"\n" not in self.buf:
            remaining = None if end is None else end - time.monotonic()
            if remaining is not None and remaining <= 0:
                return None
            if not self.sel.select(remaining):
                return None
            chunk = os.read(self.fd, 65536)
            if not chunk:
                raise EOFError
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return line.decode("utf-8", "replace")
