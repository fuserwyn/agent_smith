"""Read one (possibly multi-line) REPL entry, like the standard Python prompt."""

from __future__ import annotations

import codeop
from typing import List, Optional


class ReplReader:
    EXIT_WORDS = ("exit", "exit()", "quit", "quit()")

    def __init__(self, interactive: bool):
        self.interactive = interactive
        self.compiler = codeop.CommandCompiler()

    def read(self) -> Optional[str]:
        """One entry; None on EOF."""
        lines: List[str] = []
        while True:
            prompt = (">>> " if not lines else "... ") if self.interactive else ""
            try:
                line = input(prompt)
            except EOFError:
                return "\n".join(lines) if lines else None
            lines.append(line)
            if not lines[0].strip():
                return ""
            source = "\n".join(lines)
            if self._finished(source, lines, line):
                return source

    def _finished(self, source: str, lines: List[str], line: str) -> bool:
        try:
            complete = self.compiler(source, "<sandbox>", "exec")
        except (SyntaxError, OverflowError, ValueError):
            return True  # let the sandbox report the syntax error
        # Multi-line blocks end with an empty line, like the standard REPL.
        return complete is not None and (len(lines) == 1 or not line.strip())
