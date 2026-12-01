"""LLMClient: retries, key rotation, provider fallback and usage accounting."""

from __future__ import annotations

import logging
import random
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from agent_smith.core.llm.chat_result import ChatResult
from agent_smith.core.llm.llm_error import LLMError
from agent_smith.service.llm.chat_call import ChatCall
from agent_smith.service.llm.endpoint import Endpoint
from agent_smith.service.llm.key_pool import KeyPool


class LLMClient:
    """Calls the primary endpoint; on persistent failure falls back to the next one.

    Every HTTP attempt counts as a request. ``retries`` = failed attempts before success.
    """

    log = logging.getLogger("agent_smith.llm")

    def __init__(self, endpoints: List[Endpoint], max_attempts: int = 6, temperature: float = 0.0,
                 sleep: Callable[[float], None] = time.sleep,
                 on_event: Optional[Callable[[str, dict], None]] = None):
        if not endpoints:
            raise ValueError("at least one endpoint is required")
        self.endpoints = endpoints
        self.max_attempts = max_attempts
        self.temperature = temperature
        self._sleep = sleep
        self._on_event = on_event or (lambda kind, data: None)
        self.total_requests = 0
        # interactive use: a rate-limit wait longer than this falls back to the next endpoint instead of waiting
        # (None: wait, as benchmarks do — their time budget decides)
        self.max_wait: Optional[float] = None

    @property
    def primary(self) -> Endpoint:
        return self.endpoints[0]

    def chat(self, messages: List[Dict[str, Any]], max_tokens: int, stop: Optional[List[str]] = None,
             deadline: Optional[float] = None, temperature: Optional[float] = None) -> ChatResult:
        """Complete ``messages``. ``deadline`` is a ``time.monotonic()`` instant we must not exceed."""
        call = ChatCall(messages, max_tokens, stop, deadline, self.temperature if temperature is None else temperature)
        for index, endpoint in enumerate(self.endpoints):
            has_next = index + 1 < len(self.endpoints)
            result = self._try_endpoint(endpoint, call, has_next)
            if result is not None:
                return result
            if has_next:
                self.log.warning("falling back from %s to %s", endpoint.label, self.endpoints[index + 1].label)
                self._on_event("llm_fallback", {"from": endpoint.label, "to": self.endpoints[index + 1].label})
        raise LLMError("all LLM attempts failed: " + call.recent_errors(5), retryable=False)

    def _try_endpoint(self, endpoint: Endpoint, call: ChatCall, has_next: bool) -> Optional[ChatResult]:
        """Attempts on one endpoint; None: give up on it (the caller falls back to the next one)."""
        attempts = network_attempts = 0
        while attempts - network_attempts < self.max_attempts:
            remaining = call.remaining()
            if remaining is not None and remaining < 2:
                raise LLMError("time budget exhausted before the LLM answered: " + call.recent_errors(3),
                               retryable=False)
            ready, key = self._ready_key(endpoint, call, remaining, has_next)
            if not ready:
                return None
            attempts += 1
            try:
                return self._request(endpoint, call, key, remaining)
            except LLMError as exc:
                if exc.status is None and "network error" in str(exc) and call.deadline is not None:
                    # Connectivity problems (DNS, reset): keep trying until the time budget, not a fixed count.
                    network_attempts += 1
                if not self._after_failure(endpoint, call, key, exc, attempts, remaining, has_next):
                    return None
        return None

    def _ready_key(self, endpoint: Endpoint, call: ChatCall, remaining: Optional[float],
                   has_next: bool) -> Tuple[bool, Optional[str]]:
        """A key to use now (after any cooldown and throttling wait), or (False, None) to give up the endpoint."""
        try:
            key, wait = endpoint.keys.acquire()
        except RuntimeError as exc:
            call.errors.append(f"{endpoint.label}: {exc}")
            return False, None
        if wait:
            if remaining is not None and wait > remaining - 2:
                call.errors.append(f"{endpoint.label}: all keys cooling down")
                return False, None
            self._sleep(wait)
        return self._throttle(endpoint, call, remaining, has_next), key

    def _throttle(self, endpoint: Endpoint, call: ChatCall, remaining: Optional[float], has_next: bool) -> bool:
        """Wait for the provider's window when this request cannot fit it (from its headers)."""
        throttle = getattr(endpoint.provider, "throttle_wait", None)
        pause = throttle(call.messages, call.max_tokens) if throttle else 0.0
        if pause <= 0:
            return True
        if self.max_wait is not None and pause > self.max_wait and has_next:
            call.errors.append(f"{endpoint.label}: rate limit window resets in {pause:.0f}s")
            return False
        if remaining is not None and pause > remaining - 5:
            call.errors.append(f"{endpoint.label}: rate limit window resets in {pause:.0f}s, beyond the time budget")
            return False
        self.log.info("throttling %s: waiting %.1fs for the rate-limit window", endpoint.label, pause)
        self._on_event("llm_throttle", {"endpoint": endpoint.label, "wait_s": pause})
        self._sleep(pause)
        return True

    def _request(self, endpoint: Endpoint, call: ChatCall, key: Optional[str], remaining: Optional[float]) -> ChatResult:
        call.requests += 1
        self.total_requests += 1
        timeout = 120.0 if remaining is None else max(2.0, min(120.0, remaining - 1))
        t0 = time.monotonic()
        resp = endpoint.provider.complete(call.messages, api_key=key, max_tokens=call.max_tokens, stop=call.stop,
                                          temperature=call.temperature, timeout=timeout)
        if resp.usage_estimated:
            self.log.warning("provider returned no usage; token counts are estimated")
        return ChatResult(text=resp.text, input_tokens=resp.input_tokens, output_tokens=resp.output_tokens,
                          request_time_ms=(time.monotonic() - t0) * 1000, retries=call.retries, requests=call.requests,
                          api_url=endpoint.provider.base_url, model_name=endpoint.provider.model,
                          finish_reason=resp.finish_reason, errors=call.errors)

    def _after_failure(self, endpoint: Endpoint, call: ChatCall, key: Optional[str], exc: LLMError, attempts: int,
                       remaining: Optional[float], has_next: bool) -> bool:
        """Record a failed attempt and update the keys; True: try this endpoint again."""
        call.retries += 1
        call.errors.append(f"{endpoint.label} key {KeyPool.mask(key)}: {exc}")
        self.log.warning("LLM attempt failed (%s): %s", endpoint.label, exc)
        self._on_event("llm_retry", {"endpoint": endpoint.label, "error": str(exc)[:300], "status": exc.status})
        if exc.disable_key:
            endpoint.keys.disable(key)
        elif exc.rotate_key:
            endpoint.keys.cooldown(key, exc.retry_after or 20.0)
        if not exc.retryable:
            return False
        if exc.rotate_key and len(endpoint.keys) > 1:
            return True
        return self._backoff(exc, attempts, remaining, has_next)

    def _backoff(self, exc: LLMError, attempts: int, remaining: Optional[float], has_next: bool) -> bool:
        backoff = exc.retry_after or min(30.0, 1.5 * 2 ** (attempts - 1)) + random.random()
        if self.max_wait is not None and backoff > self.max_wait and has_next:
            return False  # interactive: move on to the next model rather than wait
        if remaining is not None:
            backoff = min(backoff, max(0.0, remaining - 3))
        self._sleep(backoff)
        return True
