"""State of one API key in a pool."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class KeyState:
    key: str
    cooldown_until: float = 0.0
    disabled: bool = False
    uses: int = 0
    failures: int = 0
