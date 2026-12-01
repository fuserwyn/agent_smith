"""Sandbox configuration (field names and defaults mirror the subject)."""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field


class SandboxConfig(BaseModel):
    """Sandbox configuration for student solutions.

    Uses allowlist approach: only imports in authorized_imports are allowed.
    Everything else is blocked by default.
    """

    authorized_imports: List[str] = Field(
        default_factory=lambda: [
            "math", "math.*",
            "collections", "collections.*",
            "itertools", "re", "json",
            "typing", "typing.*",
            "functools", "operator",
            "heapq", "bisect", "copy",
            "string", "random",
            "datetime", "datetime.*",
            "array", "cmath",
        ]
    )
    allowed_directories: List[str] = Field(default_factory=lambda: ["/testbed", "/tmp/agent"])
    max_execution_time_seconds: int = 30
    max_memory_mb: int = 512
    # --- extensions (not in the subject, all optional) ---
    max_output_chars: int = Field(
        default=20_000, description="Captured stdout above this size is truncated (explicitly reported)."
    )
