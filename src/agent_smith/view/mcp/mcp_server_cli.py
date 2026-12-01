"""Command line of the MCP servers: stdio by default, ``--http`` for streamable HTTP."""

from __future__ import annotations

import argparse
from typing import List, Optional

from mcp.server.fastmcp import FastMCP


class McpServerCli:
    @staticmethod
    def serve(mcp: FastMCP, default_port: int, argv: Optional[List[str]] = None) -> None:
        parser = argparse.ArgumentParser()
        parser.add_argument("--http", action="store_true", help="serve streamable HTTP instead of stdio")
        parser.add_argument("--host", default="127.0.0.1")
        parser.add_argument("--port", type=int, default=default_port)
        args = parser.parse_args(argv)
        if args.http:
            mcp.settings.host, mcp.settings.port = args.host, args.port
            mcp.run(transport="streamable-http")
        else:
            mcp.run()
