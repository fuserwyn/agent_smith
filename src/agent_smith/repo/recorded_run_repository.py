"""Recorded runs on disk (events.jsonl, solution.json, validation.txt) for the UI."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from agent_smith.core.errors.action_error import ActionError
from agent_smith.repo.project_paths import ProjectPaths


class RecordedRunRepository:
    ROOT = ProjectPaths.ROOT
    TRACE_ROOTS = ("benchmarks", "evaluations", "runs")
    ANSI = re.compile(r"\x1b\[[0-9;]*m")
    OVERALL = re.compile(r"^Overall:\s+(\w+)", re.M)

    @classmethod
    def verdict(cls, folder: Path) -> Optional[str]:
        v = folder / "validation.txt"
        if v.is_file():
            m = cls.OVERALL.search(cls.ANSI.sub("", v.read_text(encoding="utf-8", errors="replace")))
            if m:
                return m.group(1)
        return None

    @classmethod
    def runs(cls, limit: int = 300) -> List[Dict[str, Any]]:
        runs = []
        for base in cls.TRACE_ROOTS:
            root = cls.ROOT / base
            for trace in (root.rglob("events.jsonl") if root.is_dir() else []):
                first = cls._run_start(trace) if trace.stat().st_size else None
                if first:
                    runs.append(cls._describe(trace, first))
        # runs launched from the UI: newest first; benchmark folders: by task
        runs.sort(key=lambda r: (r["group"], -r["mtime"] if r["group"].startswith("runs") else 0, r["task_id"]))
        return runs[:limit]

    @classmethod
    def _describe(cls, trace: Path, first: Dict[str, Any]) -> Dict[str, Any]:
        rel = trace.relative_to(cls.ROOT)
        return {"path": rel.as_posix(), "group": "/".join(rel.parts[:-2]), "benchmark": first.get("benchmark"),
                "task_id": str(first.get("task_id")), "model": first.get("model"), "api_url": first.get("api_url"),
                "verdict": cls.verdict(trace.parent), "mtime": trace.stat().st_mtime}

    @staticmethod
    def _run_start(trace: Path) -> Optional[Dict[str, Any]]:
        with trace.open(encoding="utf-8", errors="replace") as fh:
            for _, line in zip(range(50), fh):
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("type") == "run_start":
                    return ev
        return None

    @classmethod
    def safe_trace_path(cls, rel: str) -> Path:
        """Resolve a trace path requested by the UI; only events.jsonl / solution.json under known folders."""
        p = (cls.ROOT / rel).resolve()
        if p.name not in ("events.jsonl", "solution.json") or not any(
                p.is_relative_to((cls.ROOT / b).resolve()) for b in cls.TRACE_ROOTS):
            raise ActionError("path not allowed")
        if not p.is_file():
            raise ActionError("no such file")
        return p
