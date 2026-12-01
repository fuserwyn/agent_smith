"""solution.json files."""

from __future__ import annotations

from pathlib import Path

from agent_smith.core.models.solution_output import SolutionOutput


class SolutionRepository:
    @staticmethod
    def write(path: str, output: SolutionOutput) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(output.model_dump_json(indent=2), encoding="utf-8")
