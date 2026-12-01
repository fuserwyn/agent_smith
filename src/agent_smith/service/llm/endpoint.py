"""A provider plus its keys."""

from __future__ import annotations

from dataclasses import dataclass

from agent_smith.core.llm.provider import Provider
from agent_smith.service.llm.key_pool import KeyPool


@dataclass
class Endpoint:
    provider: Provider
    keys: KeyPool
    name: str = ""

    @property
    def label(self) -> str:
        return f"{self.name or self.provider.base_url}:{self.provider.model}"
