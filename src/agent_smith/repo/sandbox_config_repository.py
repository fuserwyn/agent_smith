"""SandboxConfig JSON files."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from agent_smith.core.models.sandbox_config import SandboxConfig


class SandboxConfigRepository:
    @staticmethod
    def load(path: Optional[str | os.PathLike] = None) -> SandboxConfig:
        """Load a :class:`SandboxConfig` from JSON (defaults when ``path`` is None)."""
        if not path:
            return SandboxConfig()
        return SandboxConfig.model_validate(json.loads(Path(path).read_text(encoding="utf-8")))
