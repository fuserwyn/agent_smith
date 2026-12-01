"""MCP server with the mandatory SWE-bench tools (subject V.5).

Run (stdio, default):      python mcp_tools_swebench.py
Run (streamable HTTP):     python mcp_tools_swebench.py --http --port 8001

Environment:
  SWEBENCH_CONTAINER         container name/id -> tools act via `docker exec`
                             (unset -> tools act on the local filesystem)
  TESTBED_PATH               repository root (default /testbed)
  SWEBENCH_EVAL_SCRIPT_FILE  host path of the task's eval script (used by run_tests;
                             falls back to /eval.sh inside the container)
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from mcp.server.fastmcp import FastMCP

from agent_smith.service.tools.executor_factory import ExecutorFactory
from agent_smith.service.tools.mcp_tool_report import McpToolReport
from agent_smith.service.tools.swe_tools import SWEBenchTools
from agent_smith.view.mcp.mcp_server_cli import McpServerCli


class SwebenchMcpServer:
    NAME = "agent-smith-swebench"
    PORT = 8001
    TOOL_NAMES = ("read_file", "edit_file", "list_files", "search_code", "search_function_or_class_definition_in_code",
                  "find_references", "run_tests", "get_patch", "run_command")

    def __init__(self) -> None:
        self.tools = SWEBenchTools(ExecutorFactory.from_env(), eval_script=self._eval_script())
        ex = self.tools.ex
        self.mcp = FastMCP(self.NAME, instructions=f"Tools to explore and fix the repository at {ex.root}.",
                           log_level="WARNING")
        # Each result carries an execution report in _meta (commands run in the repository, timings, sizes).
        report = McpToolReport(self.NAME, "SWEBenchTools", lambda: ex.ops, self._reset,
                               lambda: {"executor": ex.kind, "target": ex.target, "repo_root": ex.root},
                               lambda: dict(self.tools.details))
        for name in self.TOOL_NAMES:
            self.mcp.add_tool(report(getattr(self, name)))

    @staticmethod
    def _eval_script() -> Optional[str]:
        path = os.environ.get("SWEBENCH_EVAL_SCRIPT_FILE")
        return Path(path).read_text(encoding="utf-8") if path and os.path.isfile(path) else None

    def _reset(self) -> None:
        self.tools.ex.reset_ops()
        self.tools.details = {}

    def read_file(self, filepath: str, start_line: int = 1, end_line: Optional[int] = None) -> str:
        """Read a file with line numbers ('<n>: <line>'). Relative paths are from the repo root.
        Reads at most 400 lines per call; use start_line/end_line to page."""
        return self.tools.read_file(filepath, start_line, end_line)

    def edit_file(self, filepath: str, old_str: str, new_str: str) -> str:
        """Replace the exact string old_str (must occur exactly once, whitespace-sensitive) with new_str.
        The edit is rejected if it would introduce a Python syntax error. Empty old_str on a missing file creates it."""
        return self.tools.edit_file(filepath, old_str, new_str)

    def list_files(self, directory: str = ".", pattern: str = "*") -> str:
        """List files under a directory whose name matches a glob pattern (e.g. '*.py', 'test_*.py')."""
        return self.tools.list_files(directory, pattern)

    def search_code(self, pattern: str, file_pattern: str = "*.py") -> str:
        """grep -E like search over the repository. Output: '/abs/path.py:<line> <content>'."""
        return self.tools.search_code(pattern, file_pattern)

    def search_function_or_class_definition_in_code(self, name: str) -> str:
        """Find where a function or class is defined (def/class). Output like search_code."""
        return self.tools.search_function_or_class_definition_in_code(name)

    def find_references(self, name: str, filepath: Optional[str] = None, line: Optional[int] = None) -> str:
        """Find all usages of a symbol (whole-word match). Matches in `filepath` near `line` are listed first."""
        return self.tools.find_references(name, filepath, line)

    def run_tests(self) -> str:
        """Run the task's evaluation script; returns a pass/fail summary plus the tail of the test output."""
        return self.tools.run_tests()

    def get_patch(self) -> str:
        """Return the unified diff of all changes (git -c core.fileMode=false diff)."""
        return self.tools.get_patch()

    def run_command(self, command: str, workdir: Optional[str] = None, timeout: int = 120) -> str:
        """Run a shell command (bash) in workdir (default: repo root). Returns exit code, stdout and stderr."""
        return self.tools.run_command(command, workdir, timeout)

    @classmethod
    def main(cls, argv=None) -> None:
        McpServerCli.serve(cls().mcp, cls.PORT, argv)
