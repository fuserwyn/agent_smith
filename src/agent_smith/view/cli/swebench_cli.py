"""SWE-bench agent CLI.

    uv run python -m <this package> --task-file ../cache/task.json --output ../cache/solution.json \\
        --model-name "model/name" --provider-url "https://provider.api/v1"    (see README, Instructions)
"""

from __future__ import annotations

import argparse
import time

from agent_smith.core.benchmark import Benchmark
from agent_smith.repo.task_repository import TaskRepository
from agent_smith.service.runner.benchmark_run import BenchmarkRun
from agent_smith.service.runner.run_options import RunOptions
from agent_smith.service.runner.swe_agent_service import SweAgentService
from agent_smith.view.cli.benchmark_cli_parser import BenchmarkCliParser


class SwebenchCli:
    @staticmethod
    def parser() -> argparse.ArgumentParser:
        ablations = SweAgentService.ABLATIONS
        p = BenchmarkCliParser.common(Benchmark.SWE_AGENT_MODULE, "Fix a SWE-bench issue with the Agent Smith code agent")
        p.add_argument("--keep-network", action="store_true", help="do not start the container with --network none")
        p.add_argument("--prompt-variant", choices=["full", "minimal"], default="full",
                       help="system prompt variant (minimal = no method section; ablation study)")
        p.add_argument("--ablation", action="append", default=[], choices=sorted(ablations),
                       help="turn one agent mechanism off, for the benchmark report's ablations (repeatable): "
                            + "; ".join(f"{k}: {v}" for k, v in sorted(ablations.items())))
        return p

    @classmethod
    def main(cls, argv=None) -> int:
        args = cls.parser().parse_args(argv)
        events = BenchmarkCliParser.setup(args)
        raw, task_error = TaskRepository.read(args.task_file)
        task_id = str(raw.get("instance_id", "unknown"))
        started = time.monotonic()
        service = SweAgentService(RunOptions.from_namespace(args), events, started)
        run = BenchmarkRun(Benchmark.SWE_BENCH, task_id, args.output, started)
        return run.execute(lambda: service.solve(raw, task_error), events)
