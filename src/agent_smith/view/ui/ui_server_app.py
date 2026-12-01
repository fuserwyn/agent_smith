"""``uv run agent-ui`` — serve the interactive UI, stream a live trace and launch runs.

    uv run agent-ui --trace runs/live.jsonl          # then open http://127.0.0.1:8765
    uv run python -m agent_mbpp ... --trace-file runs/live.jsonl

Endpoints
    GET  /                     ui/index.html
    GET  /api/info             app id, followed trace, whether runs can be launched
    GET  /events               Server-Sent Events: the followed trace, then every appended line
                               (?default=1: always the --trace file, for runs started in a terminal)
    GET  /api/actions          models (config/models.json, key present or not), SWE-bench exam pool
    GET  /api/runs             recorded runs (events.jsonl under benchmarks/, evaluations/, runs/)
    GET  /api/trace?path=...   one recorded events.jsonl / solution.json
    GET  /api/job              state of the current or last launched run
    POST /api/preview          commands an action would run (no side effects)
    POST /api/run              start an action (fixed recipes in service/ui/action_planner.py)
    POST /api/cancel           stop the running action

Standard library only. Binds to localhost; launching runs is refused on any other interface.
"""

from __future__ import annotations

import argparse
import errno
import os
from http.server import ThreadingHTTPServer
from pathlib import Path

from agent_smith.view.ui.ui_request_handler import UiRequestHandler


class UiServerApp:
    @staticmethod
    def parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(prog="agent-ui", description="Interactive Agent Smith visualiser")
        parser.add_argument("--trace", default=os.environ.get("AGENT_TRACE_FILE", "runs/live.jsonl"),
                            help="JSONL trace written by --trace-file (default runs/live.jsonl)")
        parser.add_argument("--host", default="127.0.0.1")
        parser.add_argument("--port", type=int, default=8765)
        return parser

    @classmethod
    def main(cls, argv=None) -> int:
        args = cls.parser().parse_args(argv)
        trace = Path(args.trace).resolve()
        try:
            server = ThreadingHTTPServer((args.host, args.port), UiRequestHandler.bound(trace, host=args.host))
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            print(f"agent-ui: port {args.port} is already in use — the UI is probably running already: "
                  f"open http://{args.host}:{args.port}\n"
                  f"  or start another one:  uv run agent-ui --port {args.port + 1}\n"
                  f"  or free the port:      lsof -ti tcp:{args.port} | xargs kill")
            return 1
        print(f"Agent Smith UI on http://{args.host}:{args.port}  (following {trace})")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        return 0
