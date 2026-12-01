"""HTTP error statuses of a chat-completions endpoint -> LLMError telling the client what to do."""

from __future__ import annotations

import re
import time
from typing import NoReturn, Optional

from agent_smith.core.llm.account_redactor import AccountRedactor
from agent_smith.core.llm.duration_parser import DurationParser
from agent_smith.core.llm.llm_error import LLMError
from agent_smith.core.net.http_response import HttpResponse
from agent_smith.service.llm.live_limits import LiveLimits


class HttpErrorClassifier:
    TRY_AGAIN_RE = re.compile(r"try again in\s+((?:\d+(?:\.\d+)?(?:h|ms|m|s))+)", re.I)
    TOO_LARGE_RE = re.compile(r"Request too large.*?\((OTPM|TPM)\):\s*Limit\s+(\d+),\s*Requested\s+(\d+)", re.I | re.S)
    QUOTA_MARKERS = ("per-day", "per day", "daily", "quota", "per-month")

    @classmethod
    def raise_for(cls, provider, resp: HttpResponse) -> NoReturn:
        """Raise the LLMError of an HTTP status >= 400 (may update the provider's learned limits)."""
        status = resp.status_code
        body_text = AccountRedactor.redact(resp.text[:500])
        if status == 429:
            cls._rate_limited(provider, resp, body_text)
        if status in (401, 403):
            raise LLMError(f"authentication failed ({status}): {body_text}", status, disable_key=True, rotate_key=True)
        if status == 402:
            raise LLMError(f"quota exhausted (402): {body_text}", status, disable_key=True, rotate_key=True)
        if status >= 500 or status == 408:
            raise LLMError(f"server error ({status}): {body_text}", status, retryable=True,
                           retry_after=cls.retry_after(resp))
        raise LLMError(f"request rejected ({status}): {body_text}", status, retryable=False)

    @classmethod
    def _rate_limited(cls, provider, resp: HttpResponse, body_text: str) -> NoReturn:
        if cls.quota_exhausted(resp):
            # A daily/monthly quota will not come back within this task: disable the key and move on
            # (next key or fallback provider) instead of waiting until the time budget is gone.
            LiveLimits.entry(provider.base_url, provider.model)["exhausted_at"] = time.time()
            raise LLMError(f"quota exhausted (429): {body_text}", 429, disable_key=True, rotate_key=True)
        too_large = cls.TOO_LARGE_RE.search(resp.text)
        if too_large and too_large.group(1).upper() == "OTPM":
            # max_tokens alone exceeds the per-minute output limit: it can never pass as is. Cap it for this
            # model from now on and retry at once (an answer is rarely that long anyway).
            provider.max_output_cap = max(64, int(int(too_large.group(2)) * 0.9))
            raise LLMError(f"max_tokens above the provider's output limit, capped to {provider.max_output_cap}: "
                           f"{body_text}", 429, retry_after=0.1)
        if too_large:  # the input alone exceeds the per-minute token limit: waiting will not help
            raise LLMError(f"request larger than the provider's per-minute limit: {body_text}", 429, retryable=False)
        wait = cls._wait_of(resp)
        if wait is not None:
            provider.tokens_left, provider.tokens_reset_at = 0, time.monotonic() + wait  # window full until then
        raise LLMError(f"rate limited (429): {body_text}", 429, rotate_key=True,
                       retry_after=None if wait is None else round(wait + 0.3, 2))

    @classmethod
    def _wait_of(cls, resp: HttpResponse) -> Optional[float]:
        wait = cls.retry_after(resp)
        if wait is None:
            m = cls.TRY_AGAIN_RE.search(resp.text)
            wait = DurationParser.seconds(m.group(1)) if m else None
        return wait

    @staticmethod
    def retry_after(resp: HttpResponse) -> Optional[float]:
        value = resp.headers.get("retry-after")
        try:
            return float(value) if value else None
        except ValueError:
            return None

    @classmethod
    def quota_exhausted(cls, resp: HttpResponse) -> bool:
        if any(marker in resp.text.lower() for marker in cls.QUOTA_MARKERS):
            return True
        reset = resp.headers.get("x-ratelimit-reset")
        try:  # reset more than 10 minutes away (seconds or milliseconds since epoch)
            value = float(reset) / (1000 if reset and float(reset) > 1e11 else 1)
            return value - time.time() > 600
        except (TypeError, ValueError):
            return False
