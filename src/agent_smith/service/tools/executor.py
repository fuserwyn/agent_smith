"""Where SWE-bench tools act: the interface shared by the Docker and the local executor.

Every operation is appended to ``ops`` (command, exit code, duration, bytes) so the
MCP server can report what really happened in the repository.
"""

from __future__ import annotations

import os
import shlex
import time
from typing import Any, Dict, List, Optional

from agent_smith.core.tools.command_result import CommandResult


class Executor:
    root: str
    kind: str = "base"
    target: str = ""

    def __init__(self) -> None:
        self.ops: List[Dict[str, Any]] = []

    @staticmethod
    def quote(s: str) -> str:
        return shlex.quote(str(s))

    # --- operation log -------------------------------------------------- #
    def log_op(self, op: str, command: str, t0: float, exit_code: int = 0, stdout: str = "", stderr: str = "",
               stdin_bytes: int = 0, timed_out: bool = False) -> None:
        self.ops.append({
            "op": op, "command": command[:600], "exit_code": exit_code,
            "duration_ms": round((time.monotonic() - t0) * 1000, 1),
            "stdout_bytes": len(stdout.encode()), "stderr_bytes": len(stderr.encode()), "stdin_bytes": stdin_bytes,
            "stdout_head": stdout[:300], "stderr_head": stderr[:200], "timed_out": timed_out,
        })

    def reset_ops(self) -> None:
        self.ops = []

    # --- interface ------------------------------------------------------ #
    def run(self, command: str, workdir: Optional[str] = None, timeout: float = 120,
            stdin: Optional[str] = None) -> CommandResult:
        raise NotImplementedError

    def read_text(self, path: str) -> str:
        raise NotImplementedError

    def write_text(self, path: str, content: str) -> None:
        raise NotImplementedError

    def exists(self, path: str) -> bool:
        return self.run(f"test -e {self.quote(path)}").exit_code == 0

    def is_dir(self, path: str) -> bool:
        return self.run(f"test -d {self.quote(path)}").exit_code == 0

    def resolve(self, path: Optional[str]) -> str:
        """Absolute path; relative paths are taken from the repository root."""
        if not path:
            return self.root
        path = str(path)
        if not path.startswith("/"):
            path = os.path.join(self.root, path)
        return os.path.normpath(path)
