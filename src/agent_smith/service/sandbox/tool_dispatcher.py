"""Forward a tool call made by sandboxed code to the MCP client."""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple


class ToolDispatcher:
    def __init__(self, mcp):
        self.mcp = mcp

    def dispatch(self, name: str, args: Dict[str, Any]) -> Tuple[str, bool, Dict[str, Any]]:
        """Forward a tool call to MCP. Returns (text, is_error, hop details for the trace)."""
        if self.mcp is None:
            return f"no MCP server connected (tool '{name}')", True, {}
        try:
            builtin = self._builtin(name, args)
            if builtin is not None:
                return builtin
            outcome = self.mcp.call_tool(name, args)
            return outcome.text, outcome.is_error, {"request": outcome.request, "transport": outcome.transport,
                                                     "rtt_ms": outcome.rtt_ms, "server": outcome.meta}
        except Exception as exc:  # noqa: BLE001 - surfaced as ToolError in the sandbox
            return f"{type(exc).__name__}: {exc}", True, {}

    def _builtin(self, name: str, args: Dict[str, Any]) -> Optional[Tuple[str, bool, Dict[str, Any]]]:
        """The MCP resources/prompts helpers (``list_resources()`` etc. in the sandbox)."""
        if name == "__list_resources":
            return self.mcp.list_resources(), False, {"request": {"method": "resources/list"}}
        if name == "__read_resource":
            return self.mcp.read_resource(args["uri"]), False, {"request": {"method": "resources/read",
                                                                            "params": {"uri": args["uri"]}}}
        if name == "__list_prompts":
            return self.mcp.list_prompts(), False, {"request": {"method": "prompts/list"}}
        if name == "__get_prompt":
            return self.mcp.get_prompt(args["name"], args.get("arguments")), False, {
                "request": {"method": "prompts/get", "params": args}}
        return None
