"""Result of extracting code from an LLM reply."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Extraction:
    code: Optional[str]
    format: str = "none"
    notes: List[str] = field(default_factory=list)

    @property
    def found(self) -> bool:
        return bool(self.code and self.code.strip())
