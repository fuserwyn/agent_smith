"""Task files dumped by the moulinette (and the copies handed to the MCP servers)."""

from __future__ import annotations

import json
import os
from typing import Dict, Optional, Tuple

from agent_smith.core.models.mbpp_task_input import MBPPTaskInput


class TaskRepository:
    MBPP_TASK_ENV = "MBPP_TASK_FILE"

    @staticmethod
    def read(path: str) -> Tuple[Dict, Optional[str]]:
        """The task JSON, or ({}, error message): a missing or broken file must not crash the CLI."""
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                return {}, f"task file {path} does not contain a JSON object"
            return data, None
        except FileNotFoundError:
            return {}, f"task file not found: {path}"
        except (OSError, ValueError) as exc:
            return {}, f"cannot read task file {path}: {exc}"

    @staticmethod
    def save_text(path: str, text: str) -> str:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    @classmethod
    def mbpp_from_env(cls) -> Optional[MBPPTaskInput]:
        """The MBPP task named by ``MBPP_TASK_FILE`` (set for the MCP server), else None."""
        path = os.environ.get(cls.MBPP_TASK_ENV)
        if not path or not os.path.isfile(path):
            return None
        with open(path, encoding="utf-8") as fh:
            return MBPPTaskInput.model_validate(json.load(fh))
