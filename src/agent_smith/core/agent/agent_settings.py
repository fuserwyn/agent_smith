"""Tunable behaviour of the agent loop."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional


@dataclass
class AgentSettings:
    max_output_tokens_per_call: int = 1024
    attachment_steps: int = 0  # send the attachments (images…) only in the first N requests; 0 = in every request
    observation_max_chars: int = 6000     # observation of the latest steps
    old_observation_chars: int = 800      # observations older than `keep_recent_steps`
    keep_recent_steps: int = 3
    show_budget: bool = False             # append a budget line to each observation
    idle_hint: Optional[str] = None       # added when a step printed nothing and called no tool
    safety_seconds: float = 8.0
    input_estimate_margin: float = 1.1
    stop_sequences: Optional[List[str]] = None  # None: the extractor's STOP_SEQUENCES (benchmarks)
    # long open-ended runs: only the last N steps are sent, older ones become a one-line note, so the
    # request stays inside the model's context window (None: every step, as in the benchmarks)
    max_history_steps: Optional[int] = None
