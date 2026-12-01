"""The MBPP task list of the moulinette, for the UI picker."""

from __future__ import annotations

import functools
import json
from typing import Any, Dict, List

from agent_smith.repo.project_paths import ProjectPaths


class MbppDatasetRepository:
    SOURCE = ProjectPaths.MOULINETTE / "moulinette" / "mbpp" / "data" / "sanitized_tasks.json"

    @staticmethod
    @functools.lru_cache(maxsize=1)
    def tasks() -> List[Dict[str, Any]]:
        """id, split, statement only (never the reference code or the tests)."""
        try:
            data = json.loads(MbppDatasetRepository.SOURCE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return sorted(({"id": t["task_id"], "split": t.get("split", ""),
                        "text": " ".join(str(t.get("task_definition", "")).split())}
                       for t in data if isinstance(t.get("task_id"), int)), key=lambda t: t["id"])
