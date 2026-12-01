"""Benchmark identifiers and their hard limits."""

from __future__ import annotations

from agent_smith.core.models.limits import Limits


class Benchmark:
    """Ids written to ``SolutionOutput.benchmark`` (expected by the moulinette) and the subject's limits."""

    MBPP = "mbpp"
    SWE_BENCH = "swebench"
    SWE_AGENT_MODULE = "agent_swebench"  # python -m agent_swebench (name fixed by the subject)
    MBPP_LIMITS = Limits(max_iterations=10, max_input_tokens=6_000, max_output_tokens=1_500, timeout_seconds=120)
    SWEBENCH_LIMITS = Limits(max_iterations=30, max_input_tokens=300_000, max_output_tokens=10_000,
                             timeout_seconds=900)
