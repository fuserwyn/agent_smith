"""Which model and provider a benchmark run uses."""

from __future__ import annotations

import logging
from typing import Optional, Tuple

from agent_smith.core.errors.input_error import InputError
from agent_smith.repo.env_key_repository import EnvKeyRepository
from agent_smith.repo.models_config_repository import ModelsConfigRepository


class ModelPicker:
    log = logging.getLogger("agent")

    @classmethod
    def pick(cls, model_name: Optional[str], provider_url: Optional[str], benchmark: str) -> Tuple[str, str]:
        """``--model-name`` / ``--provider-url``, or the free default of this benchmark for the keys in the env."""
        if model_name and provider_url:
            return model_name, provider_url
        cfg = ModelsConfigRepository.load()
        if provider_url:  # a provider without a model: its first default
            spec = cfg.provider_for_url(provider_url)
            entry = next((e for e in cfg.benchmark_defaults.get(benchmark) or []
                          if spec and e.get("provider") == spec.name), None)
            if entry:
                return entry["model"], provider_url
            raise InputError(f"--provider-url {provider_url} needs --model-name (no default model for it)")
        if model_name:  # a model without a provider: the provider listing it in config/models.json
            spec = next((cfg.provider_by_name(m.provider) for m in cfg.models if m.model == model_name), None)
            if spec:
                return model_name, spec.base_url
            raise InputError(f"--model-name {model_name} needs --provider-url (model not in config/models.json)")
        picked = cfg.default_model(benchmark, EnvKeyRepository.has_keys)
        if picked is None:
            raise InputError("no API key found for any default model: set one of "
                             + ", ".join(cfg.default_key_envs(benchmark))
                             + " in the environment or .env file, or pass --model-name and --provider-url")
        cls.log.info("default model for %s: %s @ %s", benchmark, *picked)
        return picked
