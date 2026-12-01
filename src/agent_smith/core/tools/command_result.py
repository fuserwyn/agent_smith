"""Result of a shell command run by a tool executor."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class CommandResult:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False

    def status_header(self) -> str:
        return f"exit_code: {self.exit_code}" + (" (TIMED OUT)" if self.timed_out else "")
