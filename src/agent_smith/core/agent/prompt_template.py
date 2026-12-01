"""``{name}`` placeholders in prompt templates."""

from __future__ import annotations

import re


class PromptTemplate:
    PLACEHOLDER = re.compile(r"\{(\w+)\}")

    @classmethod
    def fill(cls, template: str, **values: str) -> str:
        """One pass: ``{name}`` -> value; the values themselves are never re-scanned (task text may contain braces)."""
        return cls.PLACEHOLDER.sub(lambda m: values[m.group(1)] if m.group(1) in values else m.group(0), template)
