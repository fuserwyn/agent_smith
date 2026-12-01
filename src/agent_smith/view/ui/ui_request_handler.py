"""HTTP endpoints of the UI (see ``ui_server_app`` for the list).

POST requests need the ``X-Agent-Smith`` header and a matching Host/Origin, so another web page
open in the same browser cannot trigger a run.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Optional

from agent_smith.core.errors.action_error import ActionError
from agent_smith.core.net.url_parser import UrlParser
from agent_smith.repo.project_paths import ProjectPaths
from agent_smith.repo.recorded_run_repository import RecordedRunRepository
from agent_smith.service.ui.job_manager import JobManager
from agent_smith.service.ui.trace_state import TraceState
from agent_smith.view.ui.trace_streamer import TraceStreamer


class UiRequestHandler(BaseHTTPRequestHandler):
    LOOPBACK = {"127.0.0.1", "localhost", "::1"}
    # set by bound(): one handler class per server
    trace: Path = Path("runs/live.jsonl")
    host: str = "127.0.0.1"
    state: Optional[TraceState] = None
    jobs: Optional[JobManager] = None
    allow_runs: bool = True

    @classmethod
    def bound(cls, trace: Path, *, host: str = "127.0.0.1", jobs: Optional[JobManager] = None,
              state: Optional[TraceState] = None) -> type:
        """A handler class serving this trace with these jobs (http.server instantiates it per request)."""
        state = state or TraceState(trace)
        return type("BoundUiRequestHandler", (cls,), {
            "trace": trace, "host": host, "state": state, "allow_runs": host in cls.LOOPBACK,
            "jobs": jobs or JobManager(on_trace=state.set)})

    def log_message(self, *args) -> None:
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, default=str).encode(), "application/json")

    def _host_ok(self) -> bool:
        # DNS-rebinding guard: only answer requests addressed to the loopback name we serve on.
        name = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return name in self.LOOPBACK or name == self.host

    def do_GET(self) -> None:  # noqa: N802
        if not self._host_ok():
            return self._send(403, b"forbidden host", "text/plain")
        url = UrlParser.split(self.path)
        query = UrlParser.query_params(url.query)
        try:
            self._route_get(url.path, query)
        except ActionError as exc:
            self._json({"error": str(exc)}, 400)

    def _route_get(self, path: str, query) -> None:
        if path in ("/", "/index.html"):
            self._send(200, self._page(), "text/html; charset=utf-8")
        elif path == "/api/info":
            self._json({"app": "agent-smith-ui", "trace": str(self.state.get()[0]), "runs": self.allow_runs})
        elif path == "/events":
            self._stream(fixed=self.trace if query.get("default") == ["1"] else None)
        elif path == "/api/actions":
            self._json(self.jobs.planner.actions())
        elif path == "/api/runs":
            self._json(RecordedRunRepository.runs())
        elif path == "/api/trace":
            p = RecordedRunRepository.safe_trace_path(query.get("path", [""])[0])
            self._send(200, p.read_bytes(), "text/plain; charset=utf-8")
        elif path == "/api/job":
            self._json(self.jobs.snapshot())
        else:
            self._send(404, b"not found", "text/plain")

    @staticmethod
    def _page() -> bytes:
        page = ProjectPaths.UI_FILE.read_text(encoding="utf-8")
        return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' "
                "content='width=device-width, initial-scale=1'></head><body>" + page + "</body></html>").encode()

    def _post_allowed(self) -> bool:
        origin = self.headers.get("Origin")
        if not self._host_ok() or self.headers.get("X-Agent-Smith") != "1" or (
                origin and UrlParser.hostname_of(origin) not in self.LOOPBACK | {self.host}):
            self._json({"error": "forbidden"}, 403)
            return False
        if not self.allow_runs:
            self._json({"error": "launching runs is only allowed when serving on localhost"}, 403)
            return False
        return True

    def do_POST(self) -> None:  # noqa: N802
        if not self._post_allowed():
            return
        try:
            length = min(int(self.headers.get("Content-Length") or 0), 64_000)
            body = json.loads(self.rfile.read(length) or b"{}")
            action, params = str(body.get("action", "")), body.get("params") or {}
            if not isinstance(params, dict):
                raise ActionError("params must be an object")
            self._route_post(action, params)
        except (ActionError, ValueError) as exc:
            self._json({"error": str(exc)}, 400)

    def _route_post(self, action: str, params) -> None:
        if self.path == "/api/preview":
            self._json(self.jobs.planner.preview(action, params))
        elif self.path == "/api/run":
            self._json(self.jobs.start(action, params))
        elif self.path == "/api/cancel":
            self._json(self.jobs.cancel())
        else:
            self._json({"error": "not found"}, 404)

    def _stream(self, fixed: Optional[Path] = None) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        TraceStreamer(self.wfile, self.state, fixed).run()
