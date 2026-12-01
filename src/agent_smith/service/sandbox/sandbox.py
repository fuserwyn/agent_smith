"""Host side of the sandbox.

:class:`Sandbox` owns two things:

* a **worker process** (``sandbox_worker``) where untrusted code runs, and
* an optional **MCP client**; tool calls made by sandboxed code are proxied
  through the JSON protocol to this process, which forwards them to the MCP
  server. ("The sandbox wraps the MCP client, not the other way around.")

The host enforces the hard limits the worker cannot enforce on itself:
it kills the worker when the *sandbox* time (excluding tool calls) exceeds the
timeout + grace, or when its resident memory exceeds the limit, then restarts
it and reports the reset explicitly.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agent_smith.core.models.sandbox_config import SandboxConfig
from agent_smith.core.sandbox.execution_result import ExecutionResult
from agent_smith.core.sandbox.sandbox_error import SandboxError
from agent_smith.core.sandbox.tool_call_record import ToolCallRecord
from agent_smith.service.sandbox.execution_session import ExecutionSession
from agent_smith.service.sandbox.line_reader import LineReader
from agent_smith.service.sandbox.tool_dispatcher import ToolDispatcher


class Sandbox:
    """A persistent, restricted Python execution environment."""

    WORKER_PATH = Path(__file__).with_name("sandbox_worker") / "__main__.py"
    WORKER_ENV = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONIOENCODING": "utf-8", "PYTHONHASHSEED": "0"}

    def __init__(self, config: Optional[SandboxConfig] = None, mcp_client=None,
                 event_hook: Optional[Callable[[str, Dict[str, Any]], None]] = None,
                 trace_execution: bool = False):
        self.config = config or SandboxConfig()
        self.trace_execution = trace_execution
        self.mcp = mcp_client
        self.dispatcher = ToolDispatcher(mcp_client)
        self.event_hook = event_hook or (lambda kind, data: None)
        self.proc: Optional[subprocess.Popen] = None
        self.reader: Optional[LineReader] = None
        self.baseline_rss_kb = 0
        self._stderr_tail: List[str] = []
        self._scratch = tempfile.mkdtemp(prefix="agent-smith-sbx-")
        self.tool_log: List[ToolCallRecord] = []

    # ------------------------------------------------------------------ lifecycle
    def tool_specs(self) -> List[Dict[str, Any]]:
        return [t.to_worker() for t in self.mcp.tools] if self.mcp else []

    def extras(self) -> List[str]:
        return [name for name, on in (("resources", self.mcp and self.mcp.has_resources),
                                      ("prompts", self.mcp and self.mcp.has_prompts)) if on]

    def start(self) -> "Sandbox":
        cwd = next((d for d in self.config.allowed_directories if os.path.isdir(d)), self._scratch)
        # -I: isolated mode (no PYTHON* variables, no script directory on sys.path);
        # -S: no site-packages, the worker only needs the stdlib and third-party packages stay out of reach.
        self.proc = subprocess.Popen(
            [sys.executable, "-I", "-S", str(self.WORKER_PATH)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=cwd, env=dict(self.WORKER_ENV), start_new_session=True,  # Ctrl+C reaches the host only
        )
        threading.Thread(target=self._drain_stderr, args=(self.proc,), daemon=True).start()
        self.reader = LineReader(self.proc.stdout)
        self.send({"type": "init", "config": self.config.model_dump(), "tools": self.tool_specs(),
                   "extras": self.extras(), "trace": self.trace_execution})
        line = self.reader.readline(30)
        if line is None:
            self.kill()
            raise SandboxError("sandbox worker did not start: " + self.stderr_tail(20))
        self.baseline_rss_kb = int(json.loads(line).get("rss_kb", 0))
        return self

    def _drain_stderr(self, proc: subprocess.Popen) -> None:
        for raw in iter(proc.stderr.readline, b""):
            self._stderr_tail.append(raw.decode("utf-8", "replace"))
            del self._stderr_tail[:-200]

    def stderr_tail(self, lines: int) -> str:
        return "".join(self._stderr_tail[-lines:])

    def send(self, msg: Dict[str, Any]) -> None:
        assert self.proc and self.proc.stdin
        self.proc.stdin.write((json.dumps(msg) + "\n").encode())
        self.proc.stdin.flush()

    def kill(self) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                self.proc.kill()
            self.proc.wait(timeout=5)

    def restart(self) -> None:
        self.kill()
        self.start()

    def close(self) -> None:
        if self.proc and self.proc.poll() is None:
            try:
                self.send({"type": "shutdown"})
                self.proc.wait(timeout=2)
            except Exception:  # noqa: BLE001 - fall back to kill
                pass
        self.kill()
        self.proc = None

    def __enter__(self) -> "Sandbox":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.close()

    # ------------------------------------------------------------------ execution
    def execute(self, code: str) -> ExecutionResult:
        """Run ``code`` in the persistent namespace.

        ``SystemExit`` and ``KeyboardInterrupt`` raised by the code are re-raised
        here so they reach the agent loop (they are never silently swallowed).
        """
        if self.proc is None or self.proc.poll() is not None:
            self.start()
        return ExecutionSession(self, code).run()
