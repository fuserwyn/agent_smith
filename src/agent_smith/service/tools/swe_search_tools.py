"""SWE-bench search tools (output: ``/absolute/path.py:<line_number> <line_content>``)."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from agent_smith.service.tools.swe_limits import SweLimits


class SweSearchTools:
    """Mixin of :class:`SWEBenchTools`; ``self.ex`` is the executor."""

    GREP_LINE = re.compile(r"^(.*?):(\d+):(.*)$")

    def _grep(self, args: str, root: str) -> List[str]:
        excl = " ".join(f"--exclude-dir={self.ex.quote(d)}" for d in SweLimits.EXCLUDE_DIRS)
        res = self.ex.run(f"grep -rnI {excl} {args} {self.ex.quote(root)} 2>&1 | head -n {SweLimits.MAX_MATCHES + 1}",
                          timeout=90)
        return [l for l in res.stdout.splitlines() if l]

    @classmethod
    def _format_grep(cls, lines: List[str]) -> str:
        out = []
        for line in lines[:SweLimits.MAX_MATCHES]:
            m = cls.GREP_LINE.match(line)
            if not m:
                out.append(line)
                continue
            content = m.group(3)
            if len(content) > SweLimits.MAX_LINE_CHARS:
                content = content[:SweLimits.MAX_LINE_CHARS] + " [...]"
            out.append(f"{m.group(1)}:{m.group(2)} {content}")
        if len(lines) > SweLimits.MAX_MATCHES:
            out.append(f"[truncated: more than {SweLimits.MAX_MATCHES} matches; refine the pattern or file_pattern]")
        return "\n".join(out)

    def search_code(self, pattern: str, file_pattern: str = "*.py") -> str:
        include = f"--include={self.ex.quote(file_pattern)}" if file_pattern and file_pattern != "*" else ""
        lines = self._grep(f"-E {include} -e {self.ex.quote(pattern)}", self.ex.root)
        invalid = bool(lines) and lines[0].startswith("grep:")
        prefix = ""
        if invalid or not lines:
            lines, prefix = self._literal_retry(include, pattern, invalid)
        if not lines:
            return f"No matches for '{pattern}' in files matching '{file_pattern}' (searched as regex and as literal text)."
        return prefix + self._format_grep(lines)

    def _literal_retry(self, include: str, pattern: str, invalid: bool) -> Tuple[List[str], str]:
        """Agents often search for literal code such as "def f(x):", where ( ) are regex groups:
        retry as plain text before answering "no matches"."""
        literal = self._grep(f"-F {include} -e {self.ex.quote(pattern)}", self.ex.root)
        if literal and not literal[0].startswith("grep:"):
            return literal, ("[note: the pattern is not a valid extended regex; searched it as literal text]\n"
                             if invalid else "[note: no regex match; these are literal-text matches]\n")
        return [], ""

    def search_function_or_class_definition_in_code(self, name: str) -> str:
        short = name.strip().split(".")[-1]
        pattern = rf"^[[:space:]]*(async[[:space:]]+)?(def|class)[[:space:]]+{re.escape(short)}\b"
        lines = self._grep(f"-E --include='*.py' -e {self.ex.quote(pattern)}", self.ex.root)
        if not lines:
            # Fall back to assignments like `name = ...` (aliases, lambdas).
            assign = rf"^[[:space:]]*{re.escape(short)}[[:space:]]*="
            lines = self._grep(f"-E --include='*.py' -e {self.ex.quote(assign)}", self.ex.root)
            if not lines:
                return f"No definition found for '{name}'."
        return self._format_grep(lines)

    def find_references(self, name: str, filepath: Optional[str] = None, line: Optional[int] = None) -> str:
        short = name.strip().split(".")[-1]
        lines = self._grep(f"-wF --include='*.py' -e {self.ex.quote(short)}", self.ex.root)
        if not lines:
            return f"No references to '{name}' found."
        if filepath:
            # Put matches from the given file (closest to `line`) first.
            target = self.ex.resolve(filepath)
            cap = SweLimits.MAX_MATCHES
            lines = sorted(lines[:cap], key=lambda l: self._closeness(l, target, line)) + lines[cap:]
        return self._format_grep(lines)

    @staticmethod
    def _closeness(grep_line: str, target: str, line: Optional[int]) -> Tuple[int, int]:
        m = re.match(r"^(.*?):(\d+):", grep_line)
        if not m:
            return (2, 0)
        same = m.group(1) == target
        return (0 if same else 1, abs(int(m.group(2)) - int(line)) if (same and line) else 0)
