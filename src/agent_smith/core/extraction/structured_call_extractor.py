"""Non-Python reply formats (XML invoke, Hermes/JSON tool calls, ReAct) converted to Python calls."""

from __future__ import annotations

import json
import re
from typing import List, Optional, Set

from agent_smith.core.extraction.extraction import Extraction
from agent_smith.core.extraction.tool_call_renderer import ToolCallRenderer


class StructuredCallExtractor:
    INVOKE_RE = re.compile(r"<invoke\s+name=[\"']([\w.]+)[\"']\s*>(.*?)(?:</invoke>|$)", re.S)
    PARAM_RE = re.compile(r"<parameter\s+name=[\"'](\w+)[\"']\s*>(.*?)</parameter>", re.S)
    TOOL_CALL_RE = re.compile(r"<tool_call>\s*(.*?)\s*(?:</tool_call>|$)", re.S)
    REACT_RE = re.compile(r"Action:\s*([\w.]+)\s*\n\s*Action Input:\s*(.*?)(?=\n\s*(?:Observation|Thought|Action):|\Z)",
                          re.S)

    @classmethod
    def xml(cls, text: str, notes: List[str]) -> Optional[Extraction]:
        """3. XML tool calls (Anthropic style)."""
        invokes = cls.INVOKE_RE.findall(text)
        if not invokes:
            return None
        calls = [ToolCallRenderer.render(name, {k: ToolCallRenderer.coerce_param(v) for k, v in cls.PARAM_RE.findall(body)})
                 for name, body in invokes]
        notes.append("XML tool call(s) were converted to Python: " + ToolCallRenderer.summary(calls))
        return Extraction("\n".join(calls), "xml_invoke", notes)

    @classmethod
    def hermes(cls, text: str, notes: List[str]) -> Optional[Extraction]:
        """4. Hermes / JSON tool calls."""
        calls = [c for c in (cls._hermes_call(raw, notes) for raw in cls.TOOL_CALL_RE.findall(text)) if c]
        if not calls:
            return None
        notes.append("JSON tool call(s) were converted to Python: " + ToolCallRenderer.summary(calls))
        return Extraction("\n".join(calls), "hermes_tool_call", notes)

    @staticmethod
    def _hermes_call(raw: str, notes: List[str]) -> Optional[str]:
        try:
            obj = json.loads(raw)
        except ValueError:
            obj = None
        if not isinstance(obj, dict) or "name" not in obj:
            notes.append(f"Ignored an unparseable <tool_call> payload: {raw[:120]!r}")
            return None
        args = obj.get("arguments") or obj.get("parameters") or {}
        if isinstance(args, str):
            args = ToolCallRenderer.parse_json_args(args) or {}
        return ToolCallRenderer.render(str(obj["name"]), args)

    @classmethod
    def react(cls, text: str, known: Set[str], notes: List[str]) -> Optional[Extraction]:
        """5. ReAct: ``Action: t`` / ``Action Input: {...}``."""
        react = cls.REACT_RE.findall(text)
        if not react:
            return None
        calls = []
        for name, raw in react:
            args = ToolCallRenderer.parse_json_args(raw)
            if args is None:
                args = {"input": raw.strip()}
                notes.append(f"Action Input for {name} was not valid JSON; passed as a single string.")
            if name not in known and known - {"final_answer"}:
                notes.append(f"Action '{name}' is not a known tool; it was called anyway.")
            calls.append(ToolCallRenderer.render(name, args))
        notes.append("ReAct action(s) were converted to Python: " + ToolCallRenderer.summary(calls))
        return Extraction("\n".join(calls), "react", notes)
