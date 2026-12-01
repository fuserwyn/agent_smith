"""MCP result content blocks -> the text handed to sandboxed code."""

from __future__ import annotations

import json
from typing import Any


class McpContentRenderer:
    @staticmethod
    def to_text(content: Any, structured: Any = None) -> str:
        parts = []
        for block in content or []:
            btype = getattr(block, "type", "")
            if btype == "text":
                parts.append(block.text)
            elif btype == "resource":
                res = block.resource
                parts.append(getattr(res, "text", None) or f"<binary resource {res.uri}>")
            else:
                parts.append(f"<{btype} content>")
        if not parts and structured is not None:
            return json.dumps(structured, indent=2, default=str)
        return "\n".join(parts)
