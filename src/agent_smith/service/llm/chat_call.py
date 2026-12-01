"""Bookkeeping of one LLMClient.chat() call across endpoints and attempts."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ChatCall:
    messages: List[Dict[str, Any]]
    max_tokens: int
    stop: Optional[List[str]]
    deadline: Optional[float]   # a time.monotonic() instant the call must not exceed
    temperature: float
    retries: int = 0            # failed attempts before success
    requests: int = 0           # every HTTP attempt
    errors: List[str] = field(default_factory=list)

    def remaining(self) -> Optional[float]:
        return None if self.deadline is None else self.deadline - time.monotonic()

    def recent_errors(self, n: int) -> str:
        return "; ".join(self.errors[-n:])
