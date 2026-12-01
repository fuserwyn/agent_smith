"""LLM call failure, with what the client should do about it."""

from __future__ import annotations

from typing import Optional


class LLMError(Exception):
    """Base error. ``retryable`` tells the client whether trying again may help."""

    def __init__(self, message: str, status: Optional[int] = None, retryable: bool = True,
                 rotate_key: bool = False, disable_key: bool = False, retry_after: Optional[float] = None):
        super().__init__(message)
        self.status = status
        self.retryable = retryable
        self.rotate_key = rotate_key
        self.disable_key = disable_key
        self.retry_after = retry_after
