"""``uv run sandbox`` — interactive sandbox REPL.

Examples::

    uv run sandbox
    uv run sandbox sandbox_template.json
    uv run sandbox --mcp-stdio "python mcp_tools_mbpp.py" sandbox_template.json
    uv run sandbox --mcp-server http://127.0.0.1:8000/mcp
    uv run sandbox -c "print(1 + 1)"          # one-shot, non-interactive

Each entry runs inside the same restricted namespace as the agent's code
(imports, filesystem, timeout and memory limits apply) with the MCP tool
wrappers and ``final_answer`` available. ``exit`` or EOF (Ctrl+D) quits.
"""

from __future__ import annotations

import argparse
import sys
from typing import List, Optional

from agent_smith.core.sandbox.sandbox_manual import SandboxManual
from agent_smith.repo.env_file_repository import EnvFileRepository
from agent_smith.repo.sandbox_config_repository import SandboxConfigRepository
from agent_smith.service.mcp.mcp_client import MCPClient
from agent_smith.service.sandbox.sandbox import Sandbox
from agent_smith.view.cli.repl_reader import ReplReader


class SandboxCli:
    @staticmethod
    def parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(prog="sandbox", description="Agent Smith restricted Python sandbox")
        parser.add_argument("config", nargs="?", help="SandboxConfig JSON file")
        group = parser.add_mutually_exclusive_group()
        group.add_argument("--mcp-stdio", metavar="CMD", help='MCP server command, e.g. "python mcp_tools_mbpp.py"')
        group.add_argument("--mcp-server", metavar="URL", help="streamable HTTP MCP server URL")
        parser.add_argument("-c", "--command", help="execute CODE once and exit")
        parser.add_argument("--manual", action="store_true", help="print the generated sandbox manual and exit")
        parser.add_argument("--env-file", help="load environment variables from this file")
        return parser

    @classmethod
    def main(cls, argv: Optional[List[str]] = None) -> int:
        args = cls.parser().parse_args(argv)
        EnvFileRepository.load(args.env_file)
        try:
            config = SandboxConfigRepository.load(args.config)
        except Exception as exc:  # noqa: BLE001 - user-facing error
            print(f"error: invalid sandbox config: {exc}", file=sys.stderr)
            return 2
        try:
            mcp = MCPClient(stdio_command=args.mcp_stdio, url=args.mcp_server).connect() \
                if args.mcp_stdio or args.mcp_server else None
        except Exception as exc:  # noqa: BLE001
            print(f"error: {exc}", file=sys.stderr)
            return 1
        try:
            with Sandbox(config, mcp) as sandbox:
                return cls(sandbox, config, mcp, args).run()
        finally:
            if mcp:
                mcp.close()

    def __init__(self, sandbox: Sandbox, config, mcp, args: argparse.Namespace):
        self.sandbox, self.config, self.mcp, self.args = sandbox, config, mcp, args
        self.interactive = sys.stdin.isatty() and not args.command

    def run(self) -> int:
        if self.args.manual:
            print(SandboxManual.build(self.config, self.mcp))
            return 0
        if self.args.command is not None:
            return self._run_once(self.args.command)
        if self.interactive:
            print(f"Agent Smith sandbox — {SandboxManual.describe_connection(self.mcp)}")
            print("Type 'exit' or press Ctrl+D to quit.")
        code = self._repl()
        if self.interactive:
            print()
        return code

    def _repl(self) -> int:
        reader = ReplReader(self.interactive)
        while True:
            try:
                entry = reader.read()
            except KeyboardInterrupt:
                print("\nKeyboardInterrupt")
                continue
            if entry is None or entry.strip() in ReplReader.EXIT_WORDS:
                return 0
            if entry.strip():
                code = self._run_entry(entry)
                if code is not None:
                    return code

    def _run_entry(self, entry: str) -> Optional[int]:
        """Run one entry and print what it produced; an exit code when the sandbox asked to quit."""
        try:
            result = self.sandbox.execute(entry)
        except KeyboardInterrupt:
            print("KeyboardInterrupt")
            self.sandbox.restart()
            return None
        except SystemExit as exc:
            return exc.code if isinstance(exc.code, int) else 0
        text = result.render().replace("[final_answer received]", "")
        if not text.startswith("(code executed successfully"):
            print(text, end="")
        if result.is_final:
            print(f"[final_answer] {result.final_answer}", end="")
        if text.strip() or result.is_final:
            print()
        return None

    def _run_once(self, code: str) -> int:
        try:
            result = self.sandbox.execute(code)
        except SystemExit as exc:
            return exc.code if isinstance(exc.code, int) else 0
        print(result.render())
        return 0 if result.status in ("ok", "final_answer") else 1
