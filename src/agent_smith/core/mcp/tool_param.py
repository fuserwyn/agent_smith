"""One parameter of an MCP tool."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class ToolParam:
    name: str
    type: str = "Any"
    description: str = ""
    required: bool = False
    default: Any = None
    has_default: bool = False
