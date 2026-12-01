"""A URL split into the parts the project needs."""

from __future__ import annotations

from typing import NamedTuple, Optional


class SplitURL(NamedTuple):
    scheme: str
    host: str
    port: Optional[int]
    path: str   # at least "/", without the query
    query: str  # without "?"

    @property
    def target(self) -> str:
        """Request target: path and query."""
        return self.path + (f"?{self.query}" if self.query else "")
