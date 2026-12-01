"""MBPP tools: run a candidate solution against assert-style tests.

The candidate is LLM-generated, therefore untrusted: it is executed inside the
same restricted sandbox (without MCP), never with a bare ``subprocess``.
"""

from __future__ import annotations

import ast
import time
from typing import Any, Dict, List, Optional

from agent_smith.core.models.sandbox_config import SandboxConfig
from agent_smith.core.sandbox.execution_result import ExecutionResult
from agent_smith.core.tools.mbpp_report import MbppReport
from agent_smith.core.tools.mbpp_test_harness import MbppTestHarness
from agent_smith.repo.task_repository import TaskRepository
from agent_smith.service.sandbox.sandbox import Sandbox


class MbppTools:
    TEST_TIMEOUT_S = 10

    def __init__(self) -> None:
        self.ops: List[Dict[str, Any]] = []   # execution report of the last call (read by the MCP server for _meta)
        self.details: Dict[str, Any] = {}     # where the tests came from + the generated harness (for _meta)

    def run_tests(self, code: str, tests: Optional[List[str]] = None, test_imports: Optional[List[str]] = None,
                  config: Optional[SandboxConfig] = None) -> str:
        """Execute ``code`` then each test; return a readable report."""
        if not isinstance(code, str) or not code.strip():
            return "Error: 'code' must be a non-empty string containing the full solution (imports + function)."
        self.details.clear()
        if tests is None:
            task = TaskRepository.mbpp_from_env()
            if task is None:
                return "Error: no tests given and no MBPP task configured (MBPP_TASK_FILE)."
            tests, test_imports = task.test_list, task.test_imports
            self.details["source"] = (f"task.json of MBPP task {task.task_id} (dumped by the moulinette, read via "
                                      f"MBPP_TASK_FILE): public test_list from the MBPP dataset. The moulinette hides "
                                      f"the first test; it is only used at validation.")
        else:
            self.details["source"] = "tests passed explicitly by the caller (tests=...)"
        self.details.update(tests=list(tests), test_imports=list(test_imports or []))
        try:
            ast.parse(code)
        except SyntaxError as exc:
            return f"FAILED: the solution has a SyntaxError: {exc.msg} (line {exc.lineno}): {(exc.text or '').strip()}"
        return self._run_harness(MbppTestHarness.build(code, tests, test_imports), len(tests), config)

    def _run_harness(self, harness: str, n_tests: int, config: Optional[SandboxConfig]) -> str:
        cfg = (config or SandboxConfig()).model_copy(update={"max_execution_time_seconds": self.TEST_TIMEOUT_S,
                                                             "allowed_directories": ["/tmp/agent"]})
        self.details["generated"] = ("harness = candidate code + test imports + one try/except block per assert "
                                     "(prints PASS/FAIL with got/expected); executed in a fresh sandbox without MCP")
        self.details["harness"] = harness[:6000]
        t0 = time.monotonic()
        with Sandbox(cfg) as sandbox:
            result = sandbox.execute(harness)
        self._log(harness, n_tests, result, t0)
        return self._report(result, n_tests)

    def _log(self, harness: str, n_tests: int, result: ExecutionResult, t0: float) -> None:
        self.ops.append({"op": "sandbox", "command": f"Sandbox.execute(solution + {n_tests} test assertions, "
                         f"{len(harness.splitlines())} lines)", "exit_code": 0 if result.status == "ok" else 1,
                         "duration_ms": round((time.monotonic() - t0) * 1000, 1),
                         "stdout_bytes": len(result.stdout.encode()), "stderr_bytes": len((result.error or "").encode()),
                         "stdin_bytes": len(harness.encode()), "stdout_head": result.stdout[:300],
                         "stderr_head": (result.error or "")[:200], "timed_out": result.status == "timeout"})

    @staticmethod
    def _report(result: ExecutionResult, n_tests: int) -> str:
        lines = result.stdout.splitlines()
        passed = sum(1 for line in lines if line.startswith("PASS "))
        report = "\n".join(lines)
        if result.error:
            report += ("\n" if report else "") + result.error
        if result.status == "timeout":
            report += "\n[tests timed out: the solution is too slow or loops forever]"
        return f"{MbppReport.verdict(passed, n_tests, result.status == 'ok')}\n{report}".rstrip()

    def as_json(self, report: str) -> str:
        return MbppReport.as_json(report)
