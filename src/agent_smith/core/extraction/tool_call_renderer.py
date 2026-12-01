"""Turn structured tool calls (XML, JSON, ReAct) into equivalent Python."""

from __future__ import annotations

import ast
import json
import re
from typing import Any, Dict, List, Optional


class ToolCallRenderer:
    NUMBER = re.compile(r"-?\d+(\.\d+)?")

    @staticmethod
    def render(name: str, args: Dict[str, Any]) -> str:
        """Convert a structured tool call into Python source."""
        if name == "final_answer":
            value = args.get("answer", next(iter(args.values()), "")) if args else ""
            return f"final_answer({value!r})"
        rendered = ", ".join(f"{k}={v!r}" for k, v in args.items() if k.isidentifier())
        return f"result = {name}({rendered})\nprint(result)"

    @classmethod
    def coerce_param(cls, raw: str) -> Any:
        text = raw.strip()
        if text and text[0] in "[{\"" or text in ("true", "false", "null") or cls.NUMBER.fullmatch(text):
            try:
                return json.loads(text)
            except ValueError:
                pass
        return raw.strip("\n")

    @staticmethod
    def parse_json_args(raw: str) -> Optional[Dict[str, Any]]:
        raw = raw.strip()
        if not raw:
            return {}
        try:
            value = json.loads(raw)
        except ValueError:
            try:
                value = ast.literal_eval(raw)
            except (ValueError, SyntaxError):
                return None
        return value if isinstance(value, dict) else {"input": value}

    @staticmethod
    def summary(calls: List[str]) -> str:
        return " | ".join(c.split("\n")[0] for c in calls)
