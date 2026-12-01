"""Scripted provider — TESTS AND DEMOS ONLY.

Replays predefined responses so the full loop (extraction, sandbox, MCP,
metrics) can be exercised offline. It must never be used to produce benchmark
data: its api_url is ``scripted://`` so such runs are trivially identifiable.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from agent_smith.core.llm.llm_error import LLMError
from agent_smith.core.llm.llm_response import LLMResponse
from agent_smith.core.llm.token_estimator import TokenEstimator


class ScriptedProvider:
    base_url = "scripted://local"

    def __init__(self, responses: List[str], model: str = "scripted-test-model"):
        self.responses = list(responses)
        self.model = model
        self.calls: List[List[Dict[str, Any]]] = []

    def complete(self, messages: List[Dict[str, Any]], *, api_key: Optional[str], max_tokens: int,
                 stop: Optional[List[str]], temperature: float, timeout: float) -> LLMResponse:
        self.calls.append([dict(m) for m in messages])
        if not self.responses:
            raise LLMError("scripted provider has no more responses", retryable=False)
        text = self.responses.pop(0)
        for s in stop or []:
            if s in text:
                text = text.split(s, 1)[0]
        return LLMResponse(text=text, input_tokens=TokenEstimator.messages(messages),
                           output_tokens=min(max_tokens, TokenEstimator.text(text)), finish_reason="stop")
