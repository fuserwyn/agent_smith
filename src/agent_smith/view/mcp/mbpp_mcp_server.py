"""MCP server with MBPP tools.

Run (stdio, default):      python mcp_tools_mbpp.py
Run (streamable HTTP):     python mcp_tools_mbpp.py --http --port 8000   -> http://127.0.0.1:8000/mcp

Task context comes from the environment: ``MBPP_TASK_FILE`` = path to the task
JSON dumped by the moulinette. Without it, ``run_tests`` needs an explicit ``test_list``.
"""

from __future__ import annotations

from typing import List, Optional

from mcp.server.fastmcp import FastMCP

from agent_smith.repo.task_repository import TaskRepository
from agent_smith.service.tools.mbpp_tools import MbppTools
from agent_smith.service.tools.mcp_tool_report import McpToolReport
from agent_smith.view.mcp.mcp_server_cli import McpServerCli


class MbppMcpServer:
    NAME = "agent-smith-mbpp"
    PORT = 8000

    def __init__(self) -> None:
        self.tools = MbppTools()
        self.mcp = FastMCP(self.NAME, instructions="Tools to test Python solutions for MBPP tasks.", log_level="WARNING")
        report = McpToolReport(self.NAME, "mbpp_tools", lambda: self.tools.ops, self.tools.ops.clear,
                               lambda: {"executor": "sandbox", "target": "isolated sandbox worker (no MCP, no network)"},
                               lambda: dict(self.tools.details))
        self.mcp.add_tool(report(self.run_tests))
        self.mcp.resource("mbpp://task", description="The current MBPP task (JSON)")(self.task_resource)
        self.mcp.prompt(description="Instructions for solving an MBPP task")(self.solve_mbpp)

    def run_tests(self, code: str, test_list: Optional[List[str]] = None) -> str:
        """Run the task's test assertions against a candidate solution.

        `code` is the COMPLETE solution source (needed imports + the function), as a string.
        `test_list` is optional: assert statements; by default the task's public tests are used.
        Returns a JSON string {"success": bool, "passed": int, "total": int, "output": str}; `output` starts with
        'ALL TESTS PASSED (n/n)' or 'TESTS FAILED (k/n passed)' and shows got/expected for each failing test.
        """
        return self.tools.as_json(self.tools.run_tests(code, test_list))

    @staticmethod
    def task_resource() -> str:
        task = TaskRepository.mbpp_from_env()
        return task.model_dump_json(indent=2) if task else "{}"

    @staticmethod
    def solve_mbpp(task_definition: str, function_definition: str) -> str:
        return (f"Task: {task_definition}\nImplement: {function_definition}\n"
                "Write the function, verify it with run_tests(code), then call final_answer(code).")

    @classmethod
    def main(cls, argv=None) -> None:
        McpServerCli.serve(cls().mcp, cls.PORT, argv)
