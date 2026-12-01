"""config/models.json (or the file named by AGENT_SMITH_MODELS_FILE)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from agent_smith.core.config.models_config import ModelsConfig
from agent_smith.repo.project_paths import ProjectPaths


class ModelsConfigRepository:
    @staticmethod
    def load(path: Optional[str | os.PathLike] = None) -> ModelsConfig:
        # AGENT_SMITH_MODELS_FILE: your own model list (e.g. a local Ollama), same format as config/models.json
        path = Path(path or os.environ.get("AGENT_SMITH_MODELS_FILE") or ProjectPaths.CONFIG / "models.json")
        if not path.is_file():
            return ModelsConfig()
        return ModelsConfig.model_validate(json.loads(path.read_text(encoding="utf-8")))
