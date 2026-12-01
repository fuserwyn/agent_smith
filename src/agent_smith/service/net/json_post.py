"""A JSON POST over any transport."""

from __future__ import annotations

import json
from typing import Any, Callable, Dict

from agent_smith.core.net.http_response import HttpResponse


class JsonPost:
    @staticmethod
    def send(transport: Callable[..., HttpResponse], url: str, payload: Any, headers: Dict[str, str], timeout: float,
             connect_timeout: float = 10.0) -> HttpResponse:
        body = json.dumps(payload).encode("utf-8")
        return transport("POST", url, body, {**headers, "Content-Type": "application/json",
                                             "Content-Length": str(len(body))}, timeout, connect_timeout)
