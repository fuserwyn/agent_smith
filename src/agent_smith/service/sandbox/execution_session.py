"""One ``exec`` round trip with the worker: stream output, proxy tool calls, enforce the hard limits."""

from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

from agent_smith.core.sandbox.execution_result import ExecutionResult
from agent_smith.core.sandbox.tool_call_record import ToolCallRecord
from agent_smith.service.sandbox.memory_watchdog import MemoryWatchdog


class ExecutionSession:
    HARD_KILL_GRACE_S = 2.0

    def __init__(self, sandbox, code: str):
        self.sb = sandbox
        self.code = code
        self.started = time.monotonic()
        self.budget = float(sandbox.config.max_execution_time_seconds) + self.HARD_KILL_GRACE_S
        self.tool_time = 0.0
        self.out_chunks: List[str] = []
        self.calls: List[ToolCallRecord] = []
        self.mem_limit_kb = sandbox.baseline_rss_kb + sandbox.config.max_memory_mb * 1024
        self.watchdog = MemoryWatchdog(sandbox.proc.pid, self.mem_limit_kb, sandbox.kill)

    def run(self) -> ExecutionResult:
        self.sb.send({"type": "exec", "code": self.code})
        self.watchdog.start()
        try:
            while True:
                result = self._next()
                if result is not None:
                    return result
        finally:
            self.watchdog.stop()

    def _next(self) -> Optional[ExecutionResult]:
        """Handle one message of the worker; a result once the block is over."""
        sandbox_elapsed = time.monotonic() - self.started - self.tool_time
        try:
            line = self.sb.reader.readline(self.budget - sandbox_elapsed)
        except EOFError:
            return self._crashed(self.watchdog.exceeded.is_set())
        if line is None:  # hard timeout: the worker ignored SIGALRM (e.g. stuck in C code)
            return self._hard_timeout()
        msg = json.loads(line)
        kind = msg.get("type")
        if kind == "out":
            self.out_chunks.append(msg.get("data", ""))
        elif kind == "tool_call":
            self._tool_call(msg)
        elif kind == "done":
            return self._done(msg)
        return None

    def _tool_call(self, msg: Dict[str, Any]) -> None:
        t0 = time.monotonic()
        self.watchdog.in_tool.set()
        name, args = msg.get("name", ""), msg.get("args", {}) or {}
        where = {"line": msg.get("line"), "written": msg.get("written", "")}
        self.sb.event_hook("tool_call", {"name": name.lstrip("_"), "args": args, **where})
        result, is_error, hops = self.sb.dispatcher.dispatch(name, args)
        self.watchdog.in_tool.clear()
        dt = time.monotonic() - t0
        self.tool_time += dt
        rec = ToolCallRecord(name.lstrip("_"), args, result, is_error, dt * 1000)
        self.calls.append(rec)
        self.sb.tool_log.append(rec)
        self.sb.event_hook("tool_result", {"name": rec.name, "result": result, "is_error": is_error,
                                           "duration_ms": rec.duration_ms, "args": args, **where, **hops})
        reply = {"type": "tool_result", "ok": not is_error}
        reply["result" if not is_error else "error"] = result
        self.sb.send(reply)

    def _done(self, msg: Dict[str, Any]) -> ExecutionResult:
        # Allocations faster than the watchdog period are caught here: the
        # worker reports its (peak) RSS with every result.
        if int(msg.get("rss_kb", 0)) > self.mem_limit_kb and msg.get("status") != "memory":
            self.sb.kill()
            return self._crashed(memory=True)
        status = msg.get("status", "ok")
        if status == "system_exit":
            raise SystemExit(msg.get("exit_code"))
        if status == "keyboard_interrupt":
            raise KeyboardInterrupt("raised by sandboxed code")
        final = msg.get("final_answer")
        return ExecutionResult(
            status=status, stdout="".join(self.out_chunks), value=msg.get("value"), error=msg.get("error"),
            final_answer=final, is_final=final is not None, truncated=bool(msg.get("truncated")),
            duration_s=time.monotonic() - self.started, tool_calls=self.calls, trace=msg.get("trace"))

    def _hard_timeout(self) -> ExecutionResult:
        self.sb.kill()
        res = ExecutionResult(
            status="timeout", stdout="".join(self.out_chunks), tool_calls=self.calls, state_reset=True,
            error=f"TimeoutError: execution exceeded {self.sb.config.max_execution_time_seconds}s "
                  f"and the sandbox process had to be killed",
            duration_s=time.monotonic() - self.started)
        self.sb.start()
        return res

    def _crashed(self, memory: bool) -> ExecutionResult:
        proc = self.sb.proc
        if proc:
            proc.wait(timeout=5)
        if memory:
            status, error = "memory", (f"MemoryError: the code exceeded the memory limit of "
                                       f"{self.sb.config.max_memory_mb} MB and was terminated")
        else:
            tail = self.sb.stderr_tail(10).strip()
            status, error = "crash", f"SandboxCrash: the sandbox process died (exit code {proc.returncode if proc else None}). {tail}"
        res = ExecutionResult(status=status, stdout="".join(self.out_chunks), error=error, tool_calls=self.calls,
                              state_reset=True, duration_s=time.monotonic() - self.started)
        self.sb.start()
        return res
