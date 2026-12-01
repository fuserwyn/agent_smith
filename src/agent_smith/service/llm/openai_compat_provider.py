"""OpenAI-compatible chat-completions provider (OpenRouter, Groq, Gemini, Mistral, Ollama...)."""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, List, Optional

from agent_smith.core.llm.duration_parser import DurationParser
from agent_smith.core.llm.llm_error import LLMError
from agent_smith.core.llm.llm_response import LLMResponse
from agent_smith.core.llm.token_estimator import TokenEstimator
from agent_smith.core.net.http_response import HttpResponse
from agent_smith.core.net.transport_error import TransportError
from agent_smith.core.net.transport_timeout import TransportTimeout
from agent_smith.service.llm.chat_completion_parser import ChatCompletionParser
from agent_smith.service.llm.http_error_classifier import HttpErrorClassifier
from agent_smith.service.llm.live_limits import LiveLimits
from agent_smith.service.net.http_transport import HttpTransport
from agent_smith.service.net.json_post import JsonPost


class OpenAICompatProvider:
    KEEP = ("provider",)  # extra_body keys that are never dropped on a 400 (OpenRouter routing)

    def __init__(self, base_url: str, model: str, extra_headers: Optional[Dict[str, str]] = None,
                 transport: Optional[Callable[..., HttpResponse]] = None, extra_body: Optional[Dict[str, Any]] = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.extra_headers = extra_headers or {}
        # e.g. {"reasoning": {"enabled": false}}: thinking tokens count toward the output budget.
        self.extra_body = dict(extra_body or {})
        self._transport = transport or HttpTransport()
        # what the provider told us about its limits (x-ratelimit-* headers, 429 bodies): used to wait *before*
        # a request that cannot fit instead of collecting 429s
        self.tokens_left: Optional[int] = None
        self.tokens_reset_at = 0.0
        self.requests_left: Optional[int] = None
        self.requests_reset_at = 0.0
        self.max_output_cap: Optional[int] = None  # per-request output limit learned from "Request too large"

    def throttle_wait(self, messages: List[Dict[str, Any]], max_tokens: int) -> float:
        """Seconds to wait before this request fits the provider's current window (0: send now)."""
        now = time.monotonic()
        wait = 0.0
        if self.requests_left is not None and self.requests_left <= 0 and self.requests_reset_at > now:
            wait = self.requests_reset_at - now
        if self.tokens_left is not None and self.tokens_reset_at > now:
            need = TokenEstimator.messages(messages) + min(max_tokens, self.max_output_cap or max_tokens)
            if need > self.tokens_left:
                wait = max(wait, self.tokens_reset_at - now)
        return round(wait, 2)

    def complete(self, messages: List[Dict[str, Any]], *, api_key: Optional[str], max_tokens: int,
                 stop: Optional[List[str]], temperature: float, timeout: float) -> LLMResponse:
        headers = {"Content-Type": "application/json", **self.extra_headers}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        resp = self._post_dropping_options(self._payload(messages, max_tokens, stop, temperature), headers, timeout)
        self._learn(resp)
        result = self._parse(resp, messages)
        # Providers that ignore `stop` would let the model invent an Observation: cut it client-side.
        for s in stop or []:
            if s in result.text:
                result.text = result.text.split(s, 1)[0]
        return result

    def _payload(self, messages: List[Dict[str, Any]], max_tokens: int, stop: Optional[List[str]],
                 temperature: float) -> Dict[str, Any]:
        if self.max_output_cap:
            max_tokens = min(max_tokens, self.max_output_cap)
        payload: Dict[str, Any] = {"model": self.model, "messages": messages, "max_tokens": max_tokens,
                                   "temperature": temperature}
        if stop:
            payload["stop"] = stop[:4]  # many providers accept at most 4 stop sequences
        payload.update(self.extra_body)
        return payload

    def _post_dropping_options(self, payload: Dict[str, Any], headers: Dict[str, str], timeout: float) -> HttpResponse:
        """Some models reject provider-specific options (e.g. "reasoning cannot be disabled"): drop them for this
        model and retry once. The routing ("provider": which host may serve the request) is a choice of the
        user, not an option: it is never dropped."""
        resp = self._post(payload, headers, timeout)
        optional = [k for k in self.extra_body if k not in self.KEEP]
        if resp.status_code in (400, 422) and optional:
            for key in optional:
                payload.pop(key, None)
                self.extra_body.pop(key, None)
            resp = self._post(payload, headers, timeout)
        return resp

    def _post(self, payload: Dict[str, Any], headers: Dict[str, str], timeout: float) -> HttpResponse:
        try:
            return JsonPost.send(self._transport, f"{self.base_url}/chat/completions", payload, headers,
                                 timeout=timeout, connect_timeout=min(10.0, timeout))
        except TransportTimeout as exc:
            raise LLMError(f"request timed out: {exc}", retryable=True) from exc
        except TransportError as exc:
            raise LLMError(f"network error: {exc}", retryable=True) from exc

    def _learn(self, resp: HttpResponse) -> None:
        try:
            live = LiveLimits.entry(self.base_url, self.model)
            self._learn_window(resp.headers, "tokens", live)
            self._learn_window(resp.headers, "requests", live)
            live["seen"] = time.time()
        except (TypeError, ValueError):
            pass

    def _learn_window(self, h: Dict[str, str], kind: str, live: Dict[str, Any]) -> None:
        """x-ratelimit-{remaining,reset,limit}-{tokens,requests} headers."""
        if h.get(f"x-ratelimit-remaining-{kind}") is None:
            return
        left = int(float(h[f"x-ratelimit-remaining-{kind}"]))
        wait = DurationParser.seconds(h.get(f"x-ratelimit-reset-{kind}")) or 60.0
        setattr(self, f"{kind}_left", left)
        setattr(self, f"{kind}_reset_at", time.monotonic() + wait)
        live.update({f"{kind}_left": left, f"{kind}_reset": time.time() + wait})
        if h.get(f"x-ratelimit-limit-{kind}"):
            live[f"{kind}_limit"] = int(float(h[f"x-ratelimit-limit-{kind}"]))

    def _parse(self, resp: HttpResponse, messages: List[Dict[str, Any]]) -> LLMResponse:
        if resp.status_code >= 400:
            HttpErrorClassifier.raise_for(self, resp)
        return ChatCompletionParser.parse(resp, messages)
