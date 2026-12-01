"""Runs one UI job at a time in a background thread; the UI polls ``snapshot()``.

Output goes to ``runs/ui/<timestamp>-<action>/`` (commands.sh, output.log, validation.txt).
"""

from __future__ import annotations

import collections
import os
import re
import shutil
import signal
import subprocess
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agent_smith.core.benchmark import Benchmark
from agent_smith.core.errors.action_error import ActionError
from agent_smith.repo.project_paths import ProjectPaths
from agent_smith.repo.recorded_run_repository import RecordedRunRepository
from agent_smith.service.ui.action_planner import ActionPlanner
from agent_smith.service.ui.job_step import JobStep


class JobManager:
    OVERALL_LINE = re.compile(r"^Overall:\s+(\w+)")

    def __init__(self, on_trace=None, planner: Optional[ActionPlanner] = None):
        self._lock = threading.Lock()
        self._job: Optional[Dict[str, Any]] = None
        self._proc: Optional[subprocess.Popen] = None
        self._on_trace = on_trace or (lambda path: None)
        self.planner = planner or ActionPlanner()

    def running(self) -> bool:
        return bool(self._job and self._job["status"] == "running")

    def start(self, action: str, params: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock:
            if self.running():
                raise ActionError("another run is in progress")
            if not shutil.which("uv"):
                raise ActionError("uv is not on PATH")
            job_dir = self.planner.jobs_dir / f"{datetime.now():%Y-%m-%d_%H-%M-%S}-{action}"
            steps = self.planner.plan(action, params, job_dir)
            job_dir.mkdir(parents=True, exist_ok=True)
            trace = job_dir / "events.jsonl" if action in (Benchmark.MBPP, Benchmark.SWE_BENCH) else None
            self._job = self._new_job(action, params, job_dir, steps, trace)
            (job_dir / "commands.sh").write_text("#!/usr/bin/env bash\n# run from the repository root\nset -e\n"
                                                 + "\n".join(s.display() for s in steps) + "\n", encoding="utf-8")
            if trace:
                self._on_trace(trace)
            threading.Thread(target=self._run, args=(self._job, steps), daemon=True).start()
            return self.snapshot()

    @staticmethod
    def _new_job(action: str, params: Dict[str, Any], job_dir: Path, steps: List[JobStep],
                 trace: Optional[Path]) -> Dict[str, Any]:
        root = ProjectPaths.ROOT
        return {"id": job_dir.name, "action": action, "params": params, "dir": job_dir.relative_to(root).as_posix(),
                "trace": trace.relative_to(root).as_posix() if trace else None, "status": "running", "verdict": None,
                "started": time.time(), "ended": None, "log": collections.deque(maxlen=800),
                "steps": [{"key": s.key, "command": s.display(), "status": "pending", "exit_code": None} for s in steps]}

    def _run(self, job: Dict[str, Any], steps: List[JobStep]) -> None:
        for i, step in enumerate(steps):
            if job["status"] != "running":
                job["steps"][i]["status"] = "skipped"
                continue
            self._run_step(job, job["steps"][i], step)
        if job["status"] == "running":
            job["status"] = "done"
        job["ended"] = time.time()
        if job["verdict"] is None:
            job["verdict"] = RecordedRunRepository.verdict(ProjectPaths.ROOT / job["dir"])

    def _run_step(self, job: Dict[str, Any], info: Dict[str, Any], step: JobStep) -> None:
        info["status"] = "running"
        job["log"].append(f"$ {step.display()}")
        rc, out = self._spawn(job, step)
        info["exit_code"] = rc
        self._save_output(job, step, out, rc)
        if job["status"] == "cancelled":
            info["status"] = "cancelled"
        elif rc == 0 or step.key == "step_validate":  # a failed validation is a verdict, not a crash
            info["status"] = "ok" if rc == 0 else "failed"
        else:
            info["status"] = "failed"
            job["status"] = "failed"

    def _spawn(self, job: Dict[str, Any], step: JobStep) -> Tuple[int, List[str]]:
        out: List[str] = []
        try:
            self._proc = subprocess.Popen(step.argv, cwd=step.cwd, env={**os.environ, **step.env, **step.quiet_env},
                                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                                          start_new_session=True)
            for line in self._proc.stdout:
                clean = RecordedRunRepository.ANSI.sub("", line.rstrip("\n"))
                job["log"].append(clean)
                out.append(clean)
                m = self.OVERALL_LINE.match(clean.strip())
                if m:
                    job["verdict"] = m.group(1)
            rc = self._proc.wait()
        except OSError as exc:
            job["log"].append(f"error: {exc}")
            rc = 127
        self._proc = None
        return rc, out

    @staticmethod
    def _save_output(job: Dict[str, Any], step: JobStep, out: List[str], rc: int) -> None:
        folder = ProjectPaths.ROOT / job["dir"]
        with (folder / "output.log").open("a", encoding="utf-8") as fh:  # full output, the UI keeps only the tail
            fh.write(f"$ {step.display()}\n" + "\n".join(out) + f"\n[exit {rc}]\n")
        if step.key == "step_validate":  # same file name as the benchmark folders: the run list reads it
            (folder / "validation.txt").write_text("\n".join(out) + "\n", encoding="utf-8")

    def cancel(self) -> Dict[str, Any]:
        with self._lock:
            if self.running():
                self._job["status"] = "cancelled"
                proc = self._proc
                if proc and proc.poll() is None:
                    try:
                        os.killpg(proc.pid, signal.SIGTERM)  # the agent removes its container on SIGTERM
                    except ProcessLookupError:
                        pass
                    threading.Timer(8, self._force_kill, args=(proc,)).start()
            return self.snapshot()

    @staticmethod
    def _force_kill(proc: subprocess.Popen) -> None:
        if proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

    def snapshot(self) -> Dict[str, Any]:
        job = self._job
        if not job:
            return {"status": "idle"}
        out = {k: v for k, v in job.items() if k != "log"}
        out["log"] = list(job["log"])[-200:]
        out["elapsed"] = round((job["ended"] or time.time()) - job["started"], 1)
        return out
