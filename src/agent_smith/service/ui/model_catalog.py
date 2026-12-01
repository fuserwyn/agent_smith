"""The models the UI may launch (config/models.json), and whether their key is present."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from agent_smith.core.benchmark import Benchmark
from agent_smith.core.errors.action_error import ActionError
from agent_smith.repo.env_file_repository import EnvFileRepository
from agent_smith.repo.models_config_repository import ModelsConfigRepository


class ModelCatalog:
    DEFAULTS = {Benchmark.MBPP: ("groq", "openai/gpt-oss-120b"),
                Benchmark.SWE_BENCH: ("nvidia", "nvidia/nemotron-3.5-lightning-30b-a3b")}

    @staticmethod
    def choices() -> List[Dict[str, Any]]:
        cfg, have = ModelsConfigRepository.load(), EnvFileRepository.key_names()
        out = []
        for m in cfg.models:
            p = cfg.provider_by_name(m.provider)
            if not p:
                continue
            prefix = p.key_env
            key_ok = prefix is None or any(n == prefix or n == prefix + "S" or n.startswith(prefix + "_") for n in have)
            out.append({"provider": p.name, "model": m.model, "url": p.base_url, "notes": m.notes or "",
                        "key_env": prefix, "key_ok": key_ok, "paid": m.paid, "limits": "" if m.paid else p.limits})
        return out

    @classmethod
    def resolve(cls, params: Dict[str, Any], bench: str) -> Tuple[str, str]:
        """(model, provider URL) chosen in the UI, validated against config/models.json."""
        want_p = params.get("provider") or cls.DEFAULTS[bench][0]
        want_m = params.get("model") or cls.DEFAULTS[bench][1]
        for m in cls.choices():
            if m["provider"] == want_p and m["model"] == want_m:
                return m["model"], m["url"]
        spec = ModelsConfigRepository.load().provider_by_name("openrouter")
        if want_p == "openrouter" and spec and "/" in want_m:  # any model of the OpenRouter catalog
            return want_m, spec.base_url
        raise ActionError(f"unknown model {want_p}/{want_m} (not in config/models.json)")

    @classmethod
    def no_free_fallback(cls, model: str, url: str) -> Dict[str, str]:
        """A paid model runs alone: AGENT_FALLBACK=0 keeps the agent from answering with a free fallback model.
        The same model id can be free on one provider and paid on another (qwen: Groq free / OpenRouter paid)."""
        known = {(m["model"], m["url"].rstrip("/")): m["paid"] for m in cls.choices()}
        paid = known.get((model, url.rstrip("/")), "openrouter.ai" in url and not model.endswith(":free"))
        return {"AGENT_FALLBACK": "0"} if paid else {}
