"""Code written in the reasoning channel instead of the reply."""

from __future__ import annotations

import re


class ReasoningCodeRecovery:
    """Some reasoning models (gpt-oss on Groq, about one reply in two on some days) end their *reasoning* with the
    code block and return only the "Thought:" line as content. The step would then run nothing. When the content
    has no code block and the reasoning ends with one, that last block is appended to the content, so the reply
    (and llm_output in solution.json) holds exactly the code that the sandbox runs."""

    FENCED = re.compile(r"```(?:python|py)?[ \t]*\n.*?```", re.S)

    @classmethod
    def recover(cls, text: str, reasoning: str) -> str:
        if "```" in text or "```" not in reasoning:
            return text
        blocks = cls.FENCED.findall(reasoning)
        if not blocks:
            return text
        return (text.rstrip() + "\n" if text.strip() else "") + blocks[-1]
