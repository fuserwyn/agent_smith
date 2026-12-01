"""MBPP agent CLI.

    uv run python -m agent_mbpp --task-file ../cache/mbpp_task.json --output ../cache/mbpp_solution.json \\
        --model-name "model/name" --provider-url "https://provider.api/v1"
"""

from __future__ import annotations

import time

from agent_smith.core.benchmark import Benchmark
from agent_smith.repo.task_repository import TaskRepository
from agent_smith.service.runner.benchmark_run import BenchmarkRun
from agent_smith.service.runner.mbpp_agent_service import MbppAgentService
from agent_smith.service.runner.run_options import RunOptions
from agent_smith.view.cli.benchmark_cli_parser import BenchmarkCliParser


class MbppCli:
    @staticmethod
    def main(argv=None) -> int:
        started = time.monotonic()
        args = BenchmarkCliParser.common("agent_mbpp", "Solve an MBPP task with the Agent Smith code agent").parse_args(argv)
        events = BenchmarkCliParser.setup(args)
        raw, task_error = TaskRepository.read(args.task_file)
        task_id = str(raw.get("task_id", "unknown"))
        service = MbppAgentService(RunOptions.from_namespace(args), events, started)
        run = BenchmarkRun(Benchmark.MBPP, task_id, args.output, started)
        return run.execute(lambda: service.solve(raw, task_error), events)
