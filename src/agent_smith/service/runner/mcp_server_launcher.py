"""Start the benchmark's MCP server (or connect to the one given on the command line)."""

from __future__ import annotations

import os
import sys
from typing import Dict

from agent_smith.repo.project_paths import ProjectPaths
from agent_smith.service.mcp.mcp_client import MCPClient
from agent_smith.service.runner.run_options import RunOptions


class McpServerLauncher:
    @staticmethod
    def server_env(extra: Dict[str, str]) -> Dict[str, str]:
        """Environment for MCP servers: inherit PATH etc. but never the API keys."""
        env = {k: v for k, v in os.environ.items() if "API_KEY" not in k and "TOKEN" not in k.upper()}
        env.update(extra)
        env["PYTHONPATH"] = str(ProjectPaths.SRC)
        return env

    @staticmethod
    def default_command(script: str) -> str:
        return f'"{sys.executable}" "{ProjectPaths.ROOT / script}"'

    @classmethod
    def client(cls, options: RunOptions, script: str, extra_env: Dict[str, str]) -> MCPClient:
        if options.mcp_server:
            return MCPClient(url=options.mcp_server)
        return MCPClient(stdio_command=options.mcp_stdio or cls.default_command(script), env=cls.server_env(extra_env))
