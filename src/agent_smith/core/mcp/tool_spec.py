"""Tool description derived from the server's JSON schema."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from agent_smith.core.mcp.tool_param import ToolParam


@dataclass
class ToolSpec:
    """Tool description derived from the server's JSON schema."""

    name: str
    description: str = ""
    params: List[ToolParam] = field(default_factory=list)

    def signature(self) -> str:
        parts = []
        for p in self.params:
            text = f"{p.name}: {p.type}"
            if not p.required:
                text += f" = {p.default!r}" if p.has_default else " = None"
            parts.append(text)
        return f"{self.name}({', '.join(parts)}) -> str"

    def to_worker(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "doc": self.description,
            "params": [{"name": p.name, "required": p.required} for p in self.params],
        }

    def describe(self) -> Dict[str, Any]:
        return {"name": self.name, "signature": self.signature(), "description": self.description,
                "params": [{"name": p.name, "type": p.type, "required": p.required, "description": p.description}
                           for p in self.params]}
