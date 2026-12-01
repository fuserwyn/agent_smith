"""Hard per-task limits (subject, section VI.1)."""

from __future__ import annotations

from pydantic import BaseModel


class Limits(BaseModel):
    """Hard per-task limits. Token limits are cumulative over all iterations."""

    max_iterations: int
    max_input_tokens: int
    max_output_tokens: int
    timeout_seconds: float

    def capped(self, max_iterations: int | None) -> "Limits":
        """A copy with ``max_iterations`` lowered (never raised above the hard limit)."""
        limits = self.model_copy()
        if max_iterations:
            limits.max_iterations = min(max_iterations, self.max_iterations)
        return limits
