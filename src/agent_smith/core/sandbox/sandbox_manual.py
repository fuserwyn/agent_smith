"""Generate the "sandbox manual" fed to the LLM.

The manual is built dynamically from the connected MCP server's tool schemas,
so connecting a different server automatically changes what the LLM reads.
"""

from __future__ import annotations

import textwrap
from typing import List, Optional

from agent_smith.core.models.sandbox_config import SandboxConfig


class SandboxManual:
    @staticmethod
    def shorten(text: str, limit: int) -> str:
        text = " ".join(text.split())
        return text if len(text) <= limit else text[: limit - 3] + "..."

    @classmethod
    def build(cls, config: SandboxConfig, mcp=None, compact: bool = False) -> str:
        """Return the manual text. ``compact=True`` produces a terse version for tight token budgets (MBPP)."""
        return "\n".join(cls._tool_lines(mcp, compact) + [""] + cls._rules(config))

    @classmethod
    def _tool_lines(cls, mcp, compact: bool) -> List[str]:
        lines = ["## Tools (Python functions available in the sandbox; each returns a str)"]
        for tool in (mcp.tools if mcp else []):
            lines.append(f"- {tool.signature()}")
            if tool.description:
                lines.append(textwrap.indent(cls.shorten(tool.description, 160 if compact else 600), "    "))
            if not compact:
                lines += [f"      {p.name}: {cls.shorten(p.description, 200)}" for p in tool.params if p.description]
        lines.append("- final_answer(answer: str) -> None\n    Built-in. Submits your final answer and ends the task.")
        if mcp and mcp.has_resources:
            lines.append("- list_resources() / read_resource(uri) -> str   (MCP resources)")
        if mcp and mcp.has_prompts:
            lines.append("- list_prompts() / get_prompt(name, arguments: dict) -> str   (MCP prompts)")
        lines.append("Tool errors raise ToolError (catchable).")
        return lines

    @staticmethod
    def _rules(config: SandboxConfig) -> List[str]:
        return [
            "## Sandbox rules",
            f"- Allowed imports ONLY: {', '.join(config.authorized_imports)}",
            f"- Files: only under {', '.join(config.allowed_directories)} (use tools for the repository)",
            "- No network, no subprocesses, no eval/exec/open of other paths, no dunder attributes.",
            f"- Each code block: {config.max_execution_time_seconds}s timeout, {config.max_memory_mb} MB memory.",
            "- Variables persist between steps. Only print()ed output and the last expression are shown.",
        ]

    @staticmethod
    def describe_connection(mcp: Optional[object]) -> str:
        if not mcp:
            return "no MCP server connected (only final_answer is available)"
        names = ", ".join(t.name for t in mcp.tools) or "(no tools)"
        return f"MCP server '{getattr(mcp, 'server_name', '')}' — tools: {names}"
