"""The run_tests report of MBPP: readable text, and the JSON returned over MCP."""

from __future__ import annotations

import json
import re


class MbppReport:
    PASSED = "ALL TESTS PASSED"
    HEADER_RE = re.compile(r"(?:ALL TESTS PASSED \((\d+)/(\d+)\)|TESTS FAILED \((\d+)/(\d+) passed\))")

    @classmethod
    def verdict(cls, passed: int, total: int, ran_ok: bool) -> str:
        if passed == total and total > 0 and ran_ok:
            return f"{cls.PASSED} ({passed}/{total})"
        return f"TESTS FAILED ({passed}/{total} passed)"

    @classmethod
    def as_json(cls, report: str) -> str:
        """The MCP result of ``run_tests``: ``{"success", "passed", "total", "output"}`` (``output`` = the report)."""
        m = cls.HEADER_RE.match(report)
        passed, total = (int(m.group(1) or m.group(3)), int(m.group(2) or m.group(4))) if m else (0, 0)
        return json.dumps({"success": report.startswith(cls.PASSED), "passed": passed, "total": total,
                           "output": report})

    @classmethod
    def passed(cls, result: str) -> bool:
        """A run_tests result (JSON from the MCP server, or the plain report) that passed every test."""
        try:
            return bool(json.loads(result).get("success"))
        except (ValueError, AttributeError):
            return result.startswith(cls.PASSED)
