"""Shorten long tool output, keeping its head and tail (and saying so)."""

from __future__ import annotations


class TextTruncator:
    MAX_OUTPUT_CHARS = 12_000

    @staticmethod
    def middle(text: str, limit: int = MAX_OUTPUT_CHARS) -> str:
        if len(text) <= limit:
            return text
        head, tail = limit * 2 // 5, limit * 3 // 5
        return (text[:head] + f"\n\n[... output truncated: {len(text)} chars total, showing first {head} "
                f"and last {tail} ...]\n\n" + text[-tail:])
