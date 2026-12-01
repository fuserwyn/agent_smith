"""Command-line arguments and process setup shared by the two benchmark agents."""

from __future__ import annotations

import argparse
import logging
import os
import signal
import sys

from agent_smith.repo.code_log import CodeLog
from agent_smith.repo.env_file_repository import EnvFileRepository
from agent_smith.repo.event_sink import EventSink


class BenchmarkCliParser:
    @staticmethod
    def common(prog: str, description: str) -> argparse.ArgumentParser:
        p = argparse.ArgumentParser(prog=prog, description=description)
        p.add_argument("--task-file", required=True, help="task JSON dumped by the moulinette")
        p.add_argument("--output", required=True, help="where to write solution.json")
        p.add_argument("--model-name", help='e.g. "qwen/qwen3.8-27b" (default: the first free model of '
                       '`benchmark_defaults` in config/models.json whose provider has a key in the environment)')
        p.add_argument("--provider-url", help='e.g. "https://api.groq.com/openai/v1" (default: see --model-name)')
        p.add_argument("--env-file", help="load API keys from this .env file")
        p.add_argument("--sandbox-config", help="SandboxConfig JSON (default: built-in defaults)")
        p.add_argument("--max-iterations", type=int, help="override max_iterations (cannot exceed the hard limit)")
        p.add_argument("--fallback", action="store_true", help="fall back to providers listed in config/models.json")
        p.add_argument("--mcp-stdio", help="use this MCP server command instead of the default one")
        p.add_argument("--mcp-server", help="use a streamable HTTP MCP server instead of the default one")
        p.add_argument("--trace-file", default=os.environ.get("AGENT_TRACE_FILE"),
                       help="write a JSONL event trace (for the UI: uv run agent-ui --trace FILE)")
        p.add_argument("-v", "--verbose", action="store_true")
        return p

    @staticmethod
    def setup(args: argparse.Namespace) -> EventSink:
        logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, stream=sys.stderr,
                            format="%(asctime)s %(levelname)s %(name)s: %(message)s")
        EnvFileRepository.load(args.env_file, override=bool(args.env_file))
        # SIGTERM (e.g. exam timeout) -> SystemExit so `finally` blocks clean up containers.
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
        # opt-in (AGENT_SMITH_CODE_DIR): <dir>/runs/<benchmark>/<run>/step_NN.py, the code each step sent to the worker
        return EventSink(args.trace_file, listeners=[CodeLog(CodeLog.root_from_env())])
