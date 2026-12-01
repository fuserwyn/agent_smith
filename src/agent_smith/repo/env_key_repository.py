"""API keys of a provider, read from the environment."""

from __future__ import annotations

import os
from typing import List, Optional


class EnvKeyRepository:
    @staticmethod
    def keys(prefix: Optional[str]) -> List[str]:
        """Collect every API key for a provider.

        Accepted forms (all may be combined, duplicates removed, order kept)::

            OPENROUTER_API_KEY=k1
            OPENROUTER_API_KEY_2=k2 ... OPENROUTER_API_KEY_9=k9
            OPENROUTER_API_KEYS=k3,k4
        """
        if not prefix:
            return []
        found: List[str] = []
        candidates = [os.environ.get(prefix, "")]
        candidates += [os.environ.get(f"{prefix}_{i}", "") for i in range(1, 10)]
        candidates += os.environ.get(f"{prefix}S", "").split(",")
        for value in candidates:
            value = value.strip()
            if value and value not in found:
                found.append(value)
        return found

    @classmethod
    def has_keys(cls, prefix: Optional[str]) -> bool:
        return bool(cls.keys(prefix))
