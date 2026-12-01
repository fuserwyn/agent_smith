"""Actions the UI can launch: fixed command recipes, never arbitrary commands.

The browser sends an action name and a few parameters; this class validates them (model and
provider from ``config/models.json``, task ids by pattern) and builds the exact argv lists itself.
The same steps are rendered as copyable shell commands, so what the UI shows is what it runs.
"""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from agent_smith.core.benchmark import Benchmark
from agent_smith.core.errors.action_error import ActionError
from agent_smith.repo.mbpp_dataset_repository import MbppDatasetRepository
from agent_smith.repo.project_paths import ProjectPaths
from agent_smith.service.ui.docker_probe import DockerProbe
from agent_smith.service.ui.job_step import JobStep
from agent_smith.service.ui.model_catalog import ModelCatalog


class ActionPlanner:
    ROOT = ProjectPaths.ROOT
    MOULINETTE = ProjectPaths.MOULINETTE
    # rootless podman (school machines): the moulinette's copy into a container needs root-owned tar entries
    PODMAN_COMPAT = {"PYTHONPATH": "." + os.pathsep + str(ROOT / "scripts" / "podman_compat")}
    JOBS_DIR = ROOT / "runs" / "ui"
    MBPP_ID = re.compile(r"^\d{1,4}$")
    SWE_ID = re.compile(r"^[A-Za-z0-9_.\-]{3,80}$")
    # SWE-bench tasks offered in the UI: the subject's suggested starters (any other instance id can be typed in).
    STARTER_SWE_TASKS = ["sympy__sympy-14711", "sympy__sympy-13480", "pydata__xarray-4629"]
    PORTABLE_DOCKER_HOST = "\"$(docker context inspect --format '{{.Endpoints.docker.Host}}')\""
    STATIC_DEFAULTS = ((Benchmark.MBPP, {}), (Benchmark.SWE_BENCH, {"task_id": "sympy__sympy-13480"}),
                       ("sandbox", {}), ("exam", {}))
    MOUL_ENV = {"PYTHONPATH": "."}

    def __init__(self, jobs_dir: Optional[Path] = None):
        self.jobs_dir = Path(jobs_dir or self.JOBS_DIR)

    def plan(self, action: str, params: Dict[str, Any], job_dir: Path) -> List[JobStep]:
        rel = job_dir.relative_to(self.ROOT).as_posix()
        if action in (Benchmark.MBPP, Benchmark.SWE_BENCH):
            return self._benchmark_plan(action, params, rel)
        common = ["--student-path", ".", "--moulinette-path", "./moulinette", "--env-file", ".env"]
        if action == "sandbox":
            return [JobStep("step_sandbox", ["./scripts/mock_exam.sh", "sandbox", *common])]
        if action == "exam":
            return [JobStep("step_exam", ["./scripts/mock_exam.sh", "all", *common])]
        raise ActionError(f"unknown action {action!r}")

    def _benchmark_plan(self, bench: str, params: Dict[str, Any], rel: str) -> List[JobStep]:
        model, url = ModelCatalog.resolve(params, bench)
        tid = str(params.get("task_id") or "").strip()
        if bench == Benchmark.MBPP and tid and not self.MBPP_ID.match(tid):
            raise ActionError("MBPP task id must be a number")
        if bench == Benchmark.SWE_BENCH and not self.SWE_ID.match(tid):
            raise ActionError("choose a SWE-bench task")
        module = "agent_mbpp" if bench == Benchmark.MBPP else Benchmark.SWE_AGENT_MODULE
        steps = [JobStep("step_dump", ["uv", "run", "moulinette_eval", "dump", bench,
                                       *(["--task-id", tid] if tid else []), "--output", f"../{rel}/task.json"],
                         self.MOULINETTE, dict(self.MOUL_ENV)),
                 JobStep("step_agent", ["uv", "run", "python", "-m", module, "--task-file", f"{rel}/task.json",
                                        "--output", f"{rel}/solution.json", "--model-name", model, "--provider-url", url,
                                        "--env-file", ".env", "--trace-file", f"{rel}/events.jsonl"],
                         env=ModelCatalog.no_free_fallback(model, url))]
        if bench == Benchmark.SWE_BENCH:
            steps.append(JobStep("step_containers", ["docker", "ps", "-a", "--filter", "label=agent-smith"]))
        steps.append(JobStep("step_validate", ["uv", "run", "moulinette_eval", "validate", bench, f"../{rel}/task.json",
                                               f"../{rel}/solution.json"], self.MOULINETTE,
                             {**self.MOUL_ENV, "DOCKER_HOST": DockerProbe.host()}, self.PODMAN_COMPAT))
        return steps

    def preview(self, action: str, params: Dict[str, Any]) -> Dict[str, Any]:
        job_dir = self.jobs_dir / f"manual-{action}"  # copy-paste friendly; runs from the UI get a timestamped folder
        steps = self.plan(action, params, job_dir)
        rel = job_dir.relative_to(self.ROOT).as_posix()
        return {"steps": [{"key": s.key, "command": s.display()} for s in steps], "dir": rel,
                "trace": f"{rel}/events.jsonl" if action in (Benchmark.MBPP, Benchmark.SWE_BENCH) else None}

    def static_commands(self) -> Dict[str, Any]:
        """Default commands embedded in ui/index.html for when the page is opened as a file (no server).

        Same recipes as ``preview``; the machine-specific Docker socket is replaced by a portable expression.
        Refresh with ``uv run python scripts/embed_ui_commands.py`` (a test fails when they drift).
        """
        out = {}
        for action, params in self.STATIC_DEFAULTS:
            pv = self.preview(action, params)
            for step in pv["steps"]:
                step["command"] = re.sub(r"DOCKER_HOST=(?:'[^']*'|\S+)",
                                         lambda m: "DOCKER_HOST=" + self.PORTABLE_DOCKER_HOST, step["command"])
            out[action] = pv
        return out

    def actions(self) -> Dict[str, Any]:
        return {"models": ModelCatalog.choices(), "pool": list(self.STARTER_SWE_TASKS),
                "mbpp": MbppDatasetRepository.tasks(),
                "defaults": {k: {"provider": p, "model": m} for k, (p, m) in ModelCatalog.DEFAULTS.items()},
                "moulinette": (self.MOULINETTE / "pyproject.toml").is_file(), "env_file": ProjectPaths.ENV_FILE.is_file(),
                "docker": bool(shutil.which("docker")), "docker_running": DockerProbe.running(),
                "uv": bool(shutil.which("uv"))}
