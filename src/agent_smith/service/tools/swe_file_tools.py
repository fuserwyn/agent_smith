"""SWE-bench file tools: read_file, edit_file, list_files (``read_file`` -> ``<line_number>: <line_content>``)."""

from __future__ import annotations

import difflib
import os
import re
from typing import Optional

from agent_smith.service.tools.swe_limits import SweLimits


class SweFileTools:
    """Mixin of :class:`SWEBenchTools`; ``self.ex`` is the executor."""

    def read_file(self, filepath: str, start_line: int = 1, end_line: Optional[int] = None) -> str:
        path = self.ex.resolve(filepath)
        if self.ex.is_dir(path):
            return f"Error: {path} is a directory. Use list_files('{filepath}') instead."
        try:
            lines = self.ex.read_text(path).splitlines()
        except (OSError, FileNotFoundError) as exc:
            return f"Error: cannot read {path}: {exc}"
        total = len(lines)
        start = max(1, int(start_line or 1))
        end = total if end_line in (None, -1, 0) else min(int(end_line), total)
        if total == 0:
            return f"(file {path} is empty)"
        if start > total:
            return f"Error: start_line {start} is beyond the end of the file ({total} lines)."
        note = ""
        if end - start + 1 > SweLimits.MAX_READ_LINES:
            end = start + SweLimits.MAX_READ_LINES - 1
            note = (f"\n[truncated: showing lines {start}-{end} of {total}. "
                    f"Call read_file('{filepath}', {end + 1}, {min(total, end + SweLimits.MAX_READ_LINES)}) for more]")
        return "\n".join(f"{i}: {lines[i - 1]}" for i in range(start, end + 1)) + note

    def edit_file(self, filepath: str, old_str: str, new_str: str) -> str:
        path = self.ex.resolve(filepath)
        if not self.ex.exists(path):
            if old_str == "":
                self.ex.write_text(path, new_str)
                return f"Created new file {path} ({len(new_str.splitlines())} lines)."
            return f"Error: file {path} does not exist."
        try:
            original = self.ex.read_text(path)
        except OSError as exc:
            return f"Error: cannot read {path}: {exc}"
        problem = self._edit_problem(path, original, old_str, new_str)
        if problem:
            return problem
        updated = original.replace(old_str, new_str, 1)
        self.ex.write_text(path, updated)
        self._drop_bytecode(path)
        return self._edit_report(path, original, updated, old_str, new_str)

    def _edit_problem(self, path: str, original: str, old_str: str, new_str: str) -> Optional[str]:
        """Why the edit cannot be applied (no match, several matches, syntax error), or None."""
        if old_str == "":
            return "Error: old_str is empty. Provide the exact text to replace (include enough context)."
        count = original.count(old_str)
        if count == 0:
            return self._no_match(path, original, old_str)
        if count > 1:
            lines = [original.count("\n", 0, m.start()) + 1 for m in re.finditer(re.escape(old_str), original)]
            return (f"Error: old_str occurs {count} times in {path} (lines {', '.join(map(str, lines))}). "
                    f"Include more surrounding lines so it matches exactly once.")
        lint = self._syntax_problem(path, original, original.replace(old_str, new_str, 1))
        if lint:
            return (f"Error: the edit was NOT applied because it would introduce a syntax error in {path}:\n"
                    f"{lint}\nFix the indentation/syntax of new_str and try again.")
        return None

    @staticmethod
    def _edit_report(path: str, original: str, updated: str, old_str: str, new_str: str) -> str:
        first = original[: original.index(old_str)].count("\n") + 1
        last = first + new_str.count("\n")
        new_lines = updated.splitlines()
        snippet = "\n".join(f"{i}: {new_lines[i - 1]}" for i in range(max(1, first - 3), min(last + 3, len(new_lines)) + 1))
        return f"Edited {path} (replaced 1 occurrence, now lines {first}-{last}). Snippet:\n{snippet}"

    def _drop_bytecode(self, path: str) -> None:
        """Remove cached .pyc files: an edit that keeps the file size within the same second
        would otherwise be ignored by Python's mtime+size cache check."""
        if path.endswith(".py"):
            stem = os.path.splitext(os.path.basename(path))[0]
            cache = os.path.join(os.path.dirname(path), "__pycache__")
            self.ex.run(f"rm -f {self.ex.quote(cache)}/{self.ex.quote(stem)}.*.pyc", timeout=30)

    @staticmethod
    def _syntax_problem(path: str, before: str, after: str) -> Optional[str]:
        """Return a description if ``after`` fails to compile while ``before`` compiled."""
        if not path.endswith(".py"):
            return None
        try:
            compile(before, path, "exec", dont_inherit=True)
        except (SyntaxError, ValueError):
            return None  # file was already not parseable by this interpreter: don't block edits
        try:
            compile(after, path, "exec", dont_inherit=True)
        except SyntaxError as exc:
            lines = after.splitlines()
            ctx = ""
            if exc.lineno:
                lo, hi = max(1, exc.lineno - 2), min(len(lines), exc.lineno + 2)
                ctx = "\n".join(f"{i}: {lines[i - 1]}" for i in range(lo, hi + 1))
            return f"SyntaxError: {exc.msg} at line {exc.lineno}\n{ctx}"
        except ValueError as exc:
            return str(exc)
        return None

    @staticmethod
    def _no_match(path: str, original: str, old_str: str) -> str:
        msg = f"Error: old_str was not found in {path}."
        lines = original.splitlines()
        first = old_str.strip().splitlines()[0].strip() if old_str.strip() else ""
        if first:
            candidates = [(i + 1, l) for i, l in enumerate(lines) if first in l]
            if not candidates:
                close = difflib.get_close_matches(first, [l.strip() for l in lines], n=3, cutoff=0.6)
                candidates = [(i + 1, l) for i, l in enumerate(lines) if l.strip() in close][:3]
            if candidates:
                msg += " Similar lines (check whitespace/indentation):\n" + "\n".join(
                    f"{n}: {l}" for n, l in candidates[:5])
        return msg + "\nUse read_file to copy the exact text."

    def list_files(self, directory: str = ".", pattern: str = "*") -> str:
        root = self.ex.resolve(directory)
        if not self.ex.is_dir(root):
            return f"Error: {root} is not a directory."
        q, cap = self.ex.quote, SweLimits.MAX_MATCHES * 4
        prune = " -o ".join(f"-name {q(d)}" for d in SweLimits.EXCLUDE_DIRS)
        test = f"-path {q(pattern if pattern.startswith('*') else '*/' + pattern)}" if "/" in pattern \
            else f"-name {q(pattern or '*')}"
        res = self.ex.run(f"find {q(root)} \\( {prune} \\) -prune -o -type f {test} -print 2>/dev/null | sort "
                          f"| head -n {cap + 1}", timeout=60)
        files = [f for f in res.stdout.splitlines() if f]
        if not files:
            return f"No files matching '{pattern}' under {root}."
        note = ""
        if len(files) > cap:
            files = files[:cap]
            note = f"\n[truncated: more than {len(files)} files; use a narrower directory or pattern]"
        return "\n".join(files) + note
