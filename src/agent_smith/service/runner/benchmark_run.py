"""Run a benchmark agent and ALWAYS write a valid solution.json (errors go into ``error``)."""

from __future__ import annotations

import logging
import sys
from typing import Callable, Optional

from agent_smith.core.errors.input_error import InputError
from agent_smith.core.models.solution_output import SolutionOutput
from agent_smith.repo.event_sink import EventSink
from agent_smith.repo.solution_repository import SolutionRepository


class BenchmarkRun:
    def __init__(self, benchmark: str, task_id: str, output_path: str, started: float):
        self.benchmark = benchmark
        self.task_id = task_id
        self.output_path = output_path
        self.started = started

    def execute(self, body: Callable[[], SolutionOutput], events: Optional[EventSink] = None) -> int:
        """Run ``body`` and always write a solution file; returns the process exit code."""
        exit_code = 0
        try:
            output = body()
        except KeyboardInterrupt:
            output, exit_code = self._failure("interrupted (KeyboardInterrupt)"), 130
        except SystemExit as exc:
            output = self._failure(f"terminated (SystemExit {exc.code})")
            exit_code = exc.code if isinstance(exc.code, int) else 1
        except InputError as exc:
            print(f"error: {exc}", file=sys.stderr)
            output, exit_code = self._failure(str(exc)), 2
        except Exception as exc:  # noqa: BLE001 - must never crash without an output file
            logging.getLogger("agent").exception("agent failed")
            output, exit_code = self._failure(f"{type(exc).__name__}: {exc}"), 1
        SolutionRepository.write(self.output_path, output)
        if events:
            events.close()
        self._summary(output)
        return exit_code

    def _failure(self, error: str) -> SolutionOutput:
        return SolutionOutput.failure(self.benchmark, self.task_id, self.started, error)

    def _summary(self, output: SolutionOutput) -> None:
        status = "SUCCESS" if output.success else "FAILED"
        print(f"[{self.benchmark}] task {self.task_id}: {status} | iterations={output.iterations} "
              f"in={output.total_input_tokens} out={output.total_output_tokens} "
              f"time={output.total_time_seconds:.1f}s -> {self.output_path}" + (f" | {output.error}" if output.error else ""))
