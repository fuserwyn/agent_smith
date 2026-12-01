"""Durations as written in rate-limit headers and messages."""

from __future__ import annotations

import re
from typing import Optional


class DurationParser:
    DUR_RE = re.compile(r"(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m(?!s))?(?:(\d+(?:\.\d+)?)s)?(?:(\d+(?:\.\d+)?)ms)?$")

    @classmethod
    def seconds(cls, text: Optional[str]) -> Optional[float]:
        """'6.54s', '1m2.5s', '120ms', '2' (seconds) -> seconds."""
        if not text:
            return None
        text = text.strip()
        try:
            return float(text)
        except ValueError:
            pass
        m = cls.DUR_RE.match(text)
        if not m or not any(m.groups()):
            return None
        h, mi, s, ms = (float(g) if g else 0.0 for g in m.groups())
        return h * 3600 + mi * 60 + s + ms / 1000
