"""What a benchmark run was asked to do (built by the CLI from its arguments)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class RunOptions:
    task_file: str
    output: str
    model_name: Optional[str] = None
    provider_url: Optional[str] = None
    sandbox_config: Optional[str] = None
    max_iterations: Optional[int] = None
    fallback: bool = False
    mcp_stdio: Optional[str] = None
    mcp_server: Optional[str] = None
    trace_file: Optional[str] = None
    # SWE-bench only
    keep_network: bool = False
    prompt_variant: str = "full"
    ablation: List[str] = field(default_factory=list)

    @classmethod
    def from_namespace(cls, ns) -> "RunOptions":
        known = cls.__dataclass_fields__
        return cls(**{k: v for k, v in vars(ns).items() if k in known})
