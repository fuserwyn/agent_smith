"""What each (provider URL, model) last told us about its limits, for a model picker."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional


class LiveLimits:
    """Remaining requests / tokens in the current window (wall-clock reset time) and whether the quota ran out."""

    REGISTRY: Dict[tuple, Dict[str, Any]] = {}

    @classmethod
    def entry(cls, base_url: str, model: str) -> Dict[str, Any]:
        return cls.REGISTRY.setdefault((base_url.rstrip("/"), model), {})

    @classmethod
    def get(cls, base_url: str, model: str) -> Optional[Dict[str, Any]]:
        """The last limits seen for this model (None before its first answer), resets already passed dropped."""
        info = cls.REGISTRY.get((base_url.rstrip("/"), model))
        if not info:
            return None
        now, out = time.time(), dict(info)
        for k in ("tokens", "requests"):
            if out.get(k + "_reset", 0) and out[k + "_reset"] <= now:  # the window has reset: the number is stale
                out.pop(k + "_left", None)
                out.pop(k + "_reset", None)
        if out.get("exhausted_at") and now - out["exhausted_at"] > 6 * 3600:
            out.pop("exhausted_at", None)
        return out
