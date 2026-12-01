"""Result of one MCP tools/call."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict


@dataclass
class ToolOutcome:
    text: str
    is_error: bool = False
    meta: Dict[str, Any] = field(default_factory=dict)      # server execution report (_meta), if any
    request: Dict[str, Any] = field(default_factory=dict)   # JSON-RPC request sent by this client
    transport: str = ""
    rtt_ms: float = 0.0                                     # client-side round trip
