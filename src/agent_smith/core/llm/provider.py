"""What the LLM client needs from a provider."""

from __future__ import annotations

from typing import Dict, List, Optional, Protocol

from agent_smith.core.llm.llm_response import LLMResponse


class Provider(Protocol):
    """Anything that can complete a chat. Implementations: OpenAI-compatible HTTP, scripted (tests)."""

    base_url: str
    model: str

    def complete(self, messages: List[Dict[str, str]], *, api_key: Optional[str], max_tokens: int,
                 stop: Optional[List[str]], temperature: float, timeout: float) -> LLMResponse:
        ...
