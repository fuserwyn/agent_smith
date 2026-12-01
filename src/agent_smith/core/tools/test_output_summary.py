"""Pass/fail summary for the test runners used by SWE-bench repositories."""

from __future__ import annotations

import re
from typing import List, Tuple


class TestOutputSummary:
    """pytest -rA: ``PASSED path::test`` / ``FAILED path::test - msg``; sympy bin/test --verbose:
    ``test_name ok`` / ``test_name F`` / ``test_name E`` and ``tests finished: 1 passed, 3 exceptions``;
    django runtests: ``test_x (mod.Class) ... ok|FAIL|ERROR`` and ``FAILED (failures=1, errors=2)``."""

    __test__ = False  # not a pytest test class
    TOTALS_RE = re.compile(r"(tests finished:|^Ran \d+ tests|^FAILED \(|^OK( \(|$)|=+ .*(passed|failed|error).* =+)")
    SYMPY_RE = re.compile(r"tests finished: (\d+) passed(?:, (\d+) failed)?(?:, \d+ skipped)?(?:, \d+ expected to fail)?"
                          r"(?:, \d+ expected to fail but passed)?(?:, (\d+) exceptions)?")

    @classmethod
    def summarize(cls, output: str) -> str:
        passed, failed = cls._count(output)
        n_failed = len(failed)
        sympy = cls.SYMPY_RE.search(output)
        if sympy:  # sympy's own totals are authoritative
            passed = int(sympy.group(1))
            n_failed = int(sympy.group(2) or 0) + int(sympy.group(3) or 0)
        head = f"summary: {passed} passed, {n_failed} failed/errored"
        totals = [line.strip() for line in output.splitlines() if cls.TOTALS_RE.search(line.strip())]
        if totals:
            head += " | " + " | ".join(totals[-2:])
        lines = [head]
        if failed:
            lines.append("failing tests:\n  " + "\n  ".join(failed[:30]))
        return "\n".join(lines)

    @staticmethod
    def _count(output: str) -> Tuple[int, List[str]]:
        passed, failed = 0, []
        for line in output.splitlines():
            s = line.strip()
            if s.startswith(("FAILED ", "ERROR ")) and not s.startswith("FAILED ("):  # "FAILED (failures=1)" = total
                failed.append(s)
            elif s.startswith("PASSED "):
                passed += 1
            elif re.match(r"^\S.* \.\.\. (ok|skipped.*|expected failure)$", s) or re.match(r"^test_\w+ ok$", s):
                passed += 1
            elif re.match(r"^\S.* \.\.\. (FAIL|ERROR)$", s) or re.match(r"^test_\w+ [FEX]$", s):
                failed.append(s)
        return passed, failed
