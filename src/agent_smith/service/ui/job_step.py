"""One command of a UI action."""

from __future__ import annotations

import os
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

from agent_smith.repo.project_paths import ProjectPaths


@dataclass
class JobStep:
    key: str                      # UI label key (translated client-side)
    argv: List[str]
    cwd: Path = ProjectPaths.ROOT
    env: Dict[str, str] = field(default_factory=dict)
    quiet_env: Dict[str, str] = field(default_factory=dict)  # applied when it runs, not shown in the command

    def display(self) -> str:
        """The command as a user would type it from the repository root."""
        prefix = " ".join(f"{k}={shlex.quote(v)}" for k, v in self.env.items())
        cmd = f"{prefix} {shlex.join(self.argv)}" if prefix else shlex.join(self.argv)
        rel = os.path.relpath(self.cwd, ProjectPaths.ROOT)
        return cmd if rel == "." else f"(cd {shlex.quote(rel)} && {cmd})"
