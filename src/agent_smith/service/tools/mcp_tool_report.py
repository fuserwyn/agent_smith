"""Wrap plain tool functions so MCP results carry an execution report in ``_meta``.

The text content is exactly what the tool returned (clients that ignore
``_meta`` see no difference). Under ``_meta["agent_smith"]`` the server reports:
the arguments it received, the Python handler it called, every operation that
touched the repository (command, exit code, duration, bytes) and the size of
the raw vs returned output. The UI uses it to show each hop of a tool call.
"""

from __future__ import annotations

import functools
import inspect
import time
import typing
from typing import Any, Callable, Dict, List

from mcp.types import CallToolResult, TextContent


class McpToolReport:
    def __init__(self, server_name: str, handler: str, get_ops: Callable[[], List[Dict[str, Any]]],
                 reset_ops: Callable[[], None], executor_info: Callable[[], Dict[str, Any]],
                 get_details: Callable[[], Dict[str, Any]] = dict):
        self.server_name = server_name
        self.handler = handler
        self.get_ops = get_ops
        self.reset_ops = reset_ops
        self.executor_info = executor_info
        self.get_details = get_details

    def __call__(self, fn: Callable[..., str]):
        """Decorate ``fn``: same signature for FastMCP, CallToolResult with ``_meta`` as the result."""
        hints = typing.get_type_hints(fn)  # resolves string annotations in the tool's own module
        sig = inspect.signature(fn)
        sig = sig.replace(parameters=[p.replace(annotation=hints.get(p.name, p.annotation))
                                      for p in sig.parameters.values()])
        report = self

        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            bound = sig.bind(*args, **kwargs)
            bound.apply_defaults()
            return report.run(fn, bound.arguments, args, kwargs)

        wrapper.__signature__ = sig.replace(return_annotation=CallToolResult)
        wrapper.__annotations__ = {**hints, "return": CallToolResult}
        return wrapper

    def run(self, fn: Callable[..., str], received: Dict[str, Any], args: tuple, kwargs: dict) -> CallToolResult:
        self.reset_ops()
        t0 = time.monotonic()
        error = None
        try:
            text = fn(*args, **kwargs)
        except Exception as exc:  # noqa: BLE001 - reported as an MCP error result
            text, error = f"{type(exc).__name__}: {exc}", str(exc)
        return CallToolResult.model_validate({
            "content": [TextContent(type="text", text=text)],
            "isError": error is not None,
            "_meta": {"agent_smith": self._meta(fn.__name__, dict(received), text, t0)},
        })

    def _meta(self, tool: str, received: Dict[str, Any], text: str, t0: float) -> Dict[str, Any]:
        ops = list(self.get_ops())
        meta = {
            "server": self.server_name, "tool": tool, "handler": f"{self.handler}.{tool}",
            "received_args": received, "duration_ms": round((time.monotonic() - t0) * 1000, 1), "ops": ops,
            "raw_output_bytes": sum(op.get("stdout_bytes", 0) for op in ops), "result_chars": len(text),
            "result_lines": text.count("\n") + 1 if text else 0, "truncated": "truncated" in text,
            **self.executor_info(),
        }
        details = self.get_details()
        if details:
            meta["details"] = details  # where the tool's inputs came from (tests, scripts...)
        return meta
