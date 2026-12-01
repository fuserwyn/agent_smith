"""Extract executable Python from an LLM response.

Supported formats (tried in this order):

1. Python code blocks (primary):  ```python ... ```  optionally followed by <end_code>
2. <code> ... </code> tags
3. XML tool calls (Anthropic style): <invoke name="t"><parameter name="p">v</parameter></invoke>
4. JSON / Hermes tool calls:        <tool_call>{"name": "t", "arguments": {...}}</tool_call>
5. ReAct:                           Action: t  /  Action Input: {...}

Non-Python formats are converted to equivalent Python calls, so the sandbox
stays format-agnostic. Every repair is recorded in ``notes`` and reported to
the LLM ("malformed but interpreted anyway — here is how").
"""

from __future__ import annotations

import re
from typing import Iterable, List

from agent_smith.core.extraction.extraction import Extraction
from agent_smith.core.extraction.python_block_finder import PythonBlockFinder
from agent_smith.core.extraction.python_source import PythonSource
from agent_smith.core.extraction.structured_call_extractor import StructuredCallExtractor


class CodeExtractor:
    CODE_TAG_RE = re.compile(r"<code>\s*(.*?)\s*(?:</code>|$)", re.S)

    @classmethod
    def extract(cls, text: str, known_tools: Iterable[str] = (), complete: bool = False) -> Extraction:
        """Return the code to execute (or ``code=None`` when nothing usable was found).

        ``complete``: the reply ended normally (not cut by the output limit). Providers stop at ``<end_code>`` and
        often drop the ``` just before it with the stop sequence, so an unclosed block is then normal, not an error."""
        known = set(known_tools) | {"final_answer"}
        notes: List[str] = []
        text = text or ""
        found = PythonBlockFinder.extract(text, complete, notes)
        if found:
            return found
        tags = [b for b in cls.CODE_TAG_RE.findall(text) if b.strip()]
        if tags:
            return Extraction(PythonSource.clean("\n\n".join(tags), notes), "code_tag", notes)
        return (StructuredCallExtractor.xml(text, notes) or StructuredCallExtractor.hermes(text, notes)
                or StructuredCallExtractor.react(text, known, notes) or Extraction(None, "none", notes))
