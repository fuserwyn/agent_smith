"""One successful completion returned by a provider."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class LLMResponse:
    """One successful completion."""

    text: str
    input_tokens: int
    output_tokens: int
    finish_reason: str = ""
    usage_estimated: bool = False
