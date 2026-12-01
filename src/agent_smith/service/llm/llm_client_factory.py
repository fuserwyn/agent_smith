"""Create an LLMClient for ``--model-name`` / ``--provider-url`` with keys from the environment."""

from __future__ import annotations

import os
from typing import Callable, Dict, List, Optional

from agent_smith.core.config.models_config import ModelsConfig
from agent_smith.core.llm.openrouter_route import OpenRouterRoute
from agent_smith.repo.env_key_repository import EnvKeyRepository
from agent_smith.repo.models_config_repository import ModelsConfigRepository
from agent_smith.service.llm.endpoint import Endpoint
from agent_smith.service.llm.key_pool import KeyPool
from agent_smith.service.llm.llm_client import LLMClient
from agent_smith.service.llm.openai_compat_provider import OpenAICompatProvider


class LLMClientFactory:
    @classmethod
    def build(cls, model_name: str, provider_url: str, use_fallbacks: bool = False, no_fallbacks: bool = False,
              models_config: Optional[ModelsConfig] = None,
              on_event: Optional[Callable[[str, dict], None]] = None) -> LLMClient:
        """``no_fallbacks``: the caller chose this model on purpose (e.g. a paid one): never answer with another
        model. ``fallback_enabled`` in config/models.json turns fallbacks on by default; AGENT_FALLBACK=0 off."""
        cfg = models_config or ModelsConfigRepository.load()
        endpoints = [cls._primary(cfg, model_name, provider_url)]
        if not no_fallbacks and (use_fallbacks or (cfg.fallback_enabled and os.environ.get("AGENT_FALLBACK", "1") != "0")):
            endpoints += cls._fallbacks(cfg, model_name, provider_url)
        return LLMClient(endpoints, on_event=on_event)

    @staticmethod
    def _primary(cfg: ModelsConfig, model_name: str, provider_url: str) -> Endpoint:
        spec = cfg.provider_for_url(provider_url)
        keys = EnvKeyRepository.keys(spec.key_env if spec else "LLM_API_KEY") or EnvKeyRepository.keys("LLM_API_KEY")
        if not keys and spec is not None and spec.key_env:
            raise SystemExit(f"error: no API key found. Set {spec.key_env} (or {spec.key_env}_2.., "
                             f"{spec.key_env}S=k1,k2) in the environment or .env file.")
        model_id, extra_body = model_name, dict(spec.extra_body) if spec else {}
        mspec = cfg.model_spec(spec.name, model_name) if spec else None
        if mspec:  # per-model settings (e.g. reasoning off for one model of a provider) win over the provider's
            extra_body.update(mspec.extra_body)
        route = OpenRouterRoute.parse(model_name) if spec and spec.name == "openrouter" else None
        if route:  # "openai/gpt-oss-120b@groq": that model on OpenRouter, served by Groq only (billed to OpenRouter)
            model_id, extra_body["provider"] = route[0], {"only": [route[1]], "allow_fallbacks": False}
        provider = OpenAICompatProvider(provider_url, model_id, spec.extra_headers if spec else None,
                                        extra_body=extra_body or None)
        return Endpoint(provider, KeyPool(keys), spec.name if spec else "")

    @staticmethod
    def _fallbacks(cfg: ModelsConfig, model_name: str, provider_url: str) -> List[Endpoint]:
        endpoints = []
        for fb in cfg.fallbacks:
            fspec = cfg.provider_by_name(fb.provider)
            if not fspec or (fspec.base_url.rstrip("/") == provider_url.rstrip("/") and fb.model == model_name):
                continue
            fkeys = EnvKeyRepository.keys(fspec.key_env)
            if fspec.key_env and not fkeys:
                continue
            fmodel = cfg.model_spec(fspec.name, fb.model)
            fbody: Dict = {**fspec.extra_body, **(fmodel.extra_body if fmodel else {})}
            endpoints.append(Endpoint(OpenAICompatProvider(fspec.base_url, fb.model, fspec.extra_headers,
                                                           extra_body=fbody or None), KeyPool(fkeys), fspec.name))
        return endpoints
