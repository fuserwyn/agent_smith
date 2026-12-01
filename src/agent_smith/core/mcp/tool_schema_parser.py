"""JSON Schema of an MCP tool -> ToolSpec with Python type names."""

from __future__ import annotations

from typing import Any, Dict

from agent_smith.core.mcp.tool_param import ToolParam
from agent_smith.core.mcp.tool_spec import ToolSpec


class ToolSchemaParser:
    JSON_TO_PY = {"string": "str", "integer": "int", "number": "float", "boolean": "bool",
                  "array": "list", "object": "dict", "null": "None"}

    @classmethod
    def type_name(cls, schema: Dict[str, Any]) -> str:
        if "type" in schema:
            t = schema["type"]
            if isinstance(t, list):
                return " | ".join(cls.JSON_TO_PY.get(x, x) for x in t)
            return cls.JSON_TO_PY.get(t, t)
        for key in ("anyOf", "oneOf"):
            if key in schema:
                return " | ".join(cls.type_name(s) for s in schema[key])
        return "Any"

    @classmethod
    def spec(cls, name: str, description: str, input_schema: Dict[str, Any]) -> ToolSpec:
        props = (input_schema or {}).get("properties", {}) or {}
        required = set((input_schema or {}).get("required", []) or [])
        params = [ToolParam(name=pname, type=cls.type_name(schema or {}), description=(schema or {}).get("description", ""),
                            required=pname in required, default=(schema or {}).get("default"),
                            has_default="default" in (schema or {}))
                  for pname, schema in props.items()]
        # Required parameters first so positional calls follow the documented order.
        params.sort(key=lambda p: not p.required)
        return ToolSpec(name=name, description=(description or "").strip(), params=params)
