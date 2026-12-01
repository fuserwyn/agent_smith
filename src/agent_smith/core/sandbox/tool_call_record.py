"""One tool call made by sandboxed code."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class ToolCallRecord:
    name: str
    args: Dict[str, Any]
    result: str
    is_error: bool
    duration_ms: float
