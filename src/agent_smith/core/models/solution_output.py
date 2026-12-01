"""The solution.json written by both agents (mirrors the subject exactly)."""

from __future__ import annotations

import time
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from agent_smith.core.models.step_metrics import StepMetrics


class SolutionOutput(BaseModel):
    """Output from student solution, required format for evaluation.

    This is the JSON structure your agent must produce and write to solution.json.
    The moulinette validates this against task correctness and metrics limits.
    """

    task_id: str = Field(..., description="Task identifier (MBPP task_id as string, or SWE-bench instance_id)")
    benchmark: str = Field(..., description="Benchmark type: 'mbpp' or 'swebench'")
    success: bool = Field(..., description="Whether the agent believes it solved the task")
    solution: str = Field(..., description="For MBPP: the Python function code. For SWE-bench: the git patch (diff)")
    iterations: int = Field(..., description="Number of agent loop iterations used")
    total_requests: int = Field(..., description="Total number of LLM API requests made (including retries)")
    total_input_tokens: int = Field(..., description="Sum of input_tokens across all steps")
    total_output_tokens: int = Field(..., description="Sum of output_tokens across all steps")
    total_time_seconds: float = Field(..., description="Wall-clock time from agent start to finish")
    steps: List[StepMetrics] = Field(default_factory=list, description="Per-step metrics, one entry per agent iteration")
    system_prompt: str = Field(default="", description="Full system prompt sent to the LLM (for provenance checking)")
    error: Optional[str] = Field(default=None, description="Error message if the agent failed (None if successful)")
    timestamp: str = Field(
        default_factory=lambda: datetime.now().isoformat(),
        description="ISO 8601 timestamp of when the solution was produced",
    )

    @classmethod
    def failure(cls, benchmark: str, task_id: str, started: float, error: str) -> "SolutionOutput":
        """An empty, unsuccessful solution (the agent could not run): the file is written anyway."""
        return cls(task_id=str(task_id), benchmark=benchmark, success=False, solution="", iterations=0,
                   total_requests=0, total_input_tokens=0, total_output_tokens=0,
                   total_time_seconds=round(time.monotonic() - started, 3), error=error)
