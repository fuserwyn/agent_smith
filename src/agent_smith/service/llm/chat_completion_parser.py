"""A successful (HTTP 2xx) chat-completions body -> LLMResponse."""

from __future__ import annotations

from typing import Any, Dict, List, NoReturn

from agent_smith.core.llm.account_redactor import AccountRedactor
from agent_smith.core.llm.llm_error import LLMError
from agent_smith.core.llm.llm_response import LLMResponse
from agent_smith.core.llm.reasoning_code_recovery import ReasoningCodeRecovery
from agent_smith.core.llm.token_estimator import TokenEstimator
from agent_smith.core.net.http_response import HttpResponse


class ChatCompletionParser:
    @classmethod
    def parse(cls, resp: HttpResponse, messages: List[Dict[str, Any]]) -> LLMResponse:
        try:
            data = resp.json()
        except ValueError as exc:
            raise LLMError(f"invalid JSON response: {AccountRedactor.redact(resp.text[:500])}", resp.status_code) from exc
        if isinstance(data, dict) and data.get("error"):
            cls._gateway_error(data["error"])
        choices = data.get("choices") or []
        if not choices:
            raise LLMError(f"response has no choices: {str(data)[:300]}")
        msg = choices[0].get("message") or {}
        text = ReasoningCodeRecovery.recover(msg.get("content") or "",
                                             msg.get("reasoning") or msg.get("reasoning_content") or "")
        usage = data.get("usage") or {}
        in_tok, out_tok = usage.get("prompt_tokens"), usage.get("completion_tokens")
        estimated = in_tok is None or out_tok is None
        if estimated:
            in_tok = TokenEstimator.messages(messages)
            out_tok = TokenEstimator.text(text + (msg.get("reasoning") or ""))
        return LLMResponse(text=text, input_tokens=int(in_tok), output_tokens=int(out_tok),
                           finish_reason=choices[0].get("finish_reason") or "", usage_estimated=estimated)

    @staticmethod
    def _gateway_error(err: Any) -> NoReturn:
        """Some gateways (OpenRouter) return 200 with an error object, e.g. upstream rate limits."""
        code = err.get("code") if isinstance(err, dict) else None
        raise LLMError(f"provider error: {str(err)[:400]}", code if isinstance(code, int) else None,
                       rotate_key=code == 429)
