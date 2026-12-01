"""Conservative token estimates (used when a provider returns no usage, and for budget checks)."""

from __future__ import annotations

from typing import Any, Dict, List


class TokenEstimator:
    # rough cost of a non-text part (its base64 length says nothing about the tokens a model charges for it)
    PART_TOKENS = {"image_url": 1500, "input_audio": 3000, "file": 4000, "video_url": 8000}

    @staticmethod
    def text(text: str) -> int:
        """Conservative token estimate (~3 chars/token for code-heavy text)."""
        return len(text) // 3 + 1

    @classmethod
    def content(cls, content: Any) -> int:
        if isinstance(content, list):  # multimodal message: text parts + a fixed estimate per media part
            return sum(cls.text(p.get("text", "")) if p.get("type") == "text" else cls.PART_TOKENS.get(p.get("type"), 2000)
                       for p in content if isinstance(p, dict))
        return cls.text(content or "")

    @classmethod
    def messages(cls, messages: List[Dict[str, Any]]) -> int:
        return sum(cls.content(m.get("content", "")) + 4 for m in messages) + 3
