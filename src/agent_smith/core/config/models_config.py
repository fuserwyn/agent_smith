"""config/models.json: providers, free models, fallbacks and the benchmark defaults."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from pydantic import BaseModel, Field

from agent_smith.core.config.model_spec import ModelSpec
from agent_smith.core.config.provider_spec import ProviderSpec
from agent_smith.core.net.url_parser import UrlParser


class ModelsConfig(BaseModel):
    providers: List[ProviderSpec] = Field(default_factory=list)
    models: List[ModelSpec] = Field(default_factory=list)
    fallbacks: List[ModelSpec] = Field(default_factory=list)
    fallback_enabled: bool = Field(
        default=False, description="Use `fallbacks` even without --fallback (only providers with a key in env)")
    # the benchmark agents without --model-name/--provider-url: {benchmark id: [...]},
    # the first entry whose provider has a key in the environment is used
    benchmark_defaults: Dict[str, Any] = Field(default_factory=dict)

    def default_model(self, benchmark: str, has_keys: Callable[[str], bool]) -> Optional[tuple]:
        """(model, provider_url) of the first free default of ``benchmark`` whose provider has a key, else None.

        ``has_keys(prefix)`` tells whether the environment holds a key for that env-var prefix."""
        for entry in self.benchmark_defaults.get(benchmark) or []:
            spec = self.provider_by_name(entry.get("provider", ""))
            if spec and (not spec.key_env or has_keys(spec.key_env)):
                return entry["model"], spec.base_url
        return None

    def provider_by_name(self, name: str) -> Optional[ProviderSpec]:
        return next((p for p in self.providers if p.name == name), None)

    def model_spec(self, provider: str, model: str) -> Optional[ModelSpec]:
        return next((m for m in self.models if m.provider == provider and m.model == model), None)

    def provider_for_url(self, url: str) -> Optional[ProviderSpec]:
        host = UrlParser.hostname_of(url)
        for spec in self.providers:
            if any(host == h or host.endswith("." + h) for h in spec.hosts):
                return spec
        return None

    def default_key_envs(self, benchmark: str) -> List[str]:
        """Env-var prefixes of the providers of ``benchmark``'s defaults (for the 'no key' message)."""
        specs = [self.provider_by_name(e["provider"]) for e in self.benchmark_defaults.get(benchmark) or []]
        return sorted({s.key_env for s in specs if s and s.key_env})
