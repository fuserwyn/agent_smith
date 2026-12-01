"""``vendor/model@provider``: pin an OpenRouter model to one host."""

from __future__ import annotations

from typing import Optional


class OpenRouterRoute:
    @staticmethod
    def parse(model_name: str) -> Optional[tuple]:
        """``vendor/model@provider`` -> (``vendor/model``, ``provider``), else None."""
        if "@" not in model_name:
            return None
        model, _, host = model_name.rpartition("@")
        return (model, host) if model and host and "/" in model and host.replace("-", "").isalnum() else None
