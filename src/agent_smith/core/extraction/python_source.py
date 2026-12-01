"""Small repairs of model-written Python before it runs."""

from __future__ import annotations

import ast
import textwrap
from typing import List

from agent_smith.core.extraction.reply_format import ReplyFormat


class PythonSource:
    PROMPTS = (">>> ", "... ")

    @staticmethod
    def parses(code: str) -> bool:
        try:
            ast.parse(code)
            return True
        except SyntaxError:
            return False

    @classmethod
    def clean(cls, code: str, notes: List[str]) -> str:
        """Drop <end_code>, REPL prompts and a uniform indentation; every repair is noted."""
        code = code.replace(ReplyFormat.END_CODE, "").replace("\r\n", "\n")
        lines = code.split("\n")
        if any(line.startswith(">>> ") for line in lines):
            code = "\n".join(line[4:] for line in lines if line.startswith(cls.PROMPTS))
            notes.append("Interactive-prompt markers ('>>> ', '... ') were stripped from your code.")
        if not cls.parses(code):
            dedented = textwrap.dedent(code)
            if dedented != code and cls.parses(dedented):
                notes.append("Your code was uniformly indented; it was dedented before execution.")
                code = dedented
        return code.strip("\n")
