""".env files: load KEY=VALUE lines into the environment, list the names that are set.

API keys are NEVER stored in code or in config files: config files only name
the environment variables that hold them.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import List, Optional, Set, Tuple

from agent_smith.repo.project_paths import ProjectPaths


class EnvFileRepository:
    API_KEY_NAME = re.compile(r"^\w+_API_KEYS?(_\d)?$")

    @classmethod
    def load(cls, path: Optional[str | os.PathLike] = None, override: bool = False) -> List[str]:
        """Load ``KEY=VALUE`` lines from a .env file into ``os.environ``.

        Supports comments, blank lines, ``export KEY=...`` and single/double quotes.
        Returns the list of keys that were set. Missing file -> no-op.
        """
        candidates = [Path(path)] if path else [Path.cwd() / ".env", ProjectPaths.ENV_FILE]
        for candidate in candidates:
            if candidate.is_file():
                return cls._apply(candidate, override)
        return []

    @classmethod
    def _apply(cls, path: Path, override: bool) -> List[str]:
        loaded: List[str] = []
        for raw in path.read_text(encoding="utf-8").splitlines():
            pair = cls.parse_line(raw)
            if pair and (override or pair[0] not in os.environ):
                os.environ[pair[0]] = pair[1]
                loaded.append(pair[0])
        return loaded

    @staticmethod
    def parse_line(raw: str) -> Optional[Tuple[str, str]]:
        """``export KEY="v" # c`` -> ("KEY", "v"); None for blanks and comments."""
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            return None
        key, value = line.removeprefix("export ").split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        return key, value

    @classmethod
    def key_names(cls, env_file: Path = ProjectPaths.ENV_FILE) -> Set[str]:
        """Names of variables with a non-empty value in .env (values are never read out)."""
        names = set()
        if env_file.is_file():
            for raw in env_file.read_text(encoding="utf-8").splitlines():
                line = raw.strip().removeprefix("export ")
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    if v.strip().strip("'\""):
                        names.add(k.strip())
        return names | {k for k, v in os.environ.items() if v and cls.API_KEY_NAME.match(k)}
