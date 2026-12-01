"""Fenced Python code blocks in an LLM reply (format 1, the primary one)."""

from __future__ import annotations

import re
import textwrap
from typing import List, Optional

from agent_smith.core.extraction.extraction import Extraction
from agent_smith.core.extraction.python_source import PythonSource
from agent_smith.core.extraction.reply_format import ReplyFormat


class PythonBlockFinder:
    FENCE_RE = re.compile(r"```[ \t]*([A-Za-z0-9_+\-]*)[ \t]*\n(.*?)```", re.S)
    OPEN_FENCE_RE = re.compile(r"```[ \t]*(python|py|python3)?[ \t]*\n(.*)$", re.S | re.I)
    PY_OPEN_RE = re.compile(r"```[ \t]*(?:python|py|python3|py3)[ \t]*\n", re.I)
    PY_LANGS = {"python", "py", "python3", "py3"}

    @classmethod
    def extract(cls, text: str, complete: bool, notes: List[str]) -> Optional[Extraction]:
        """```python blocks first (``` inside their strings does not end them), then other fences, then an
        unclosed block. None when the reply has no fenced code at all."""
        blocks = cls.python_blocks(text) or cls._fenced(text, notes)
        if blocks:
            if len(blocks) > 1:
                notes.append(f"{len(blocks)} code blocks were found; they were executed sequentially as one program.")
            return Extraction(PythonSource.clean("\n\n".join(blocks), notes), "python_block", notes)
        return cls._unclosed(text, complete, notes)

    @classmethod
    def python_blocks(cls, text: str) -> List[str]:
        """```python blocks whose code may itself contain ``` (Markdown in a string: a README, a final answer).
        For each opening fence the closing one is the first ``` after which the code parses; if none parses,
        the first ``` (the classic reading). Blocks that are not closed are left to the caller."""
        out: List[str] = []
        pos = 0
        while True:
            m = cls.PY_OPEN_RE.search(text, pos)
            start = m.end() if m else 0
            ends = [e.start() for e in re.finditer(r"```", text[start:])] if m else []
            if not ends:
                return out
            tail = len(text) - start  # the block may run to the end (its own fence taken by the stop sequence)
            pick = next((e for e in [*ends, tail] if PythonSource.parses(textwrap.dedent(cls._body(text, start, e)))),
                        ends[0])
            if pick == tail:
                out.append(cls._body(text, start, tail))
                return out
            out.append(text[start:start + pick])
            pos = start + pick + 3

    @staticmethod
    def _body(text: str, start: int, end: int) -> str:
        return text[start:start + end].replace(ReplyFormat.END_CODE, "").rstrip().removesuffix("```")

    @classmethod
    def _fenced(cls, text: str, notes: List[str]) -> List[str]:
        blocks = [(lang.lower(), body) for lang, body in cls.FENCE_RE.findall(text)]
        py_blocks = [b for lang, b in blocks if lang in cls.PY_LANGS]
        if py_blocks:
            return py_blocks
        untagged = [b for lang, b in blocks if lang in ("", "text", "code") and b.strip()
                    and PythonSource.parses(textwrap.dedent(b))]
        if untagged:
            notes.append("Code block had no 'python' language tag; it was interpreted as Python.")
        return untagged

    @classmethod
    def _unclosed(cls, text: str, complete: bool, notes: List[str]) -> Optional[Extraction]:
        m = cls.OPEN_FENCE_RE.search(text)
        if not (m and m.group(2).strip()):
            return None
        body = m.group(2)
        if complete:  # the stop sequence took the closing fence: the block is whole
            return Extraction(PythonSource.clean(body.rstrip().removesuffix("```"), notes), "python_block", notes)
        notes.append("Your ```python block was not closed with ```; everything after the opening fence "
                     "was interpreted as code.")
        return Extraction(PythonSource.clean(body.replace("```", ""), notes), "python_block_unclosed", notes)
