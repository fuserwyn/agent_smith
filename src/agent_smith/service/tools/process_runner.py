"""Run a command and capture its output, never raising on timeouts or a missing binary."""

from __future__ import annotations

import subprocess
from typing import Optional, Sequence

from agent_smith.core.tools.command_result import CommandResult


class ProcessRunner:
    @staticmethod
    def run(argv: Sequence[str], timeout: float, stdin: Optional[str], cwd: Optional[str] = None) -> CommandResult:
        try:
            proc = subprocess.run(list(argv), input=stdin, capture_output=True, text=True, timeout=timeout, cwd=cwd,
                                  errors="replace")
            return CommandResult(proc.returncode, proc.stdout, proc.stderr)
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout.decode(errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err = exc.stderr.decode(errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            return CommandResult(124, out, err + f"\n[command timed out after {timeout}s]", timed_out=True)
        except FileNotFoundError as exc:
            return CommandResult(127, "", str(exc))
