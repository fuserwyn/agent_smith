"""A completion plus the bookkeeping the agent needs for StepMetrics."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List


@dataclass
class ChatResult:
    """A completion plus the bookkeeping the agent needs for StepMetrics."""

    text: str
    input_tokens: int
    output_tokens: int
    request_time_ms: float
    retries: int
    requests: int
    api_url: str
    model_name: str
    finish_reason: str = ""
    errors: List[str] = field(default_factory=list)
