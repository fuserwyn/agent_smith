"""The observation text of a step that ran code."""

from __future__ import annotations

from typing import List, Optional

from agent_smith.core.agent.agent_settings import AgentSettings
from agent_smith.core.agent.budget import Budget
from agent_smith.core.agent.observation_text import ObservationText
from agent_smith.core.models.step_metrics import StepMetrics
from agent_smith.core.sandbox.execution_result import ExecutionResult


class ObservationBuilder:
    def __init__(self, settings: AgentSettings, budget: Budget, steps: List[StepMetrics]):
        self.settings = settings
        self.budget = budget
        self.steps = steps

    def build(self, notes: List[str], result: Optional[ExecutionResult], code: str) -> str:
        parts = [f"[NOTE] {n}" for n in notes]
        if result is not None:
            parts.append(result.render())
            if self.settings.idle_hint and result.idle:
                parts.append(f"[HINT] {self.settings.idle_hint}")
        repeated = [st.step for st in self.steps[-6:] if code and st.sandbox_input == code]
        if repeated:
            parts.append(ObservationText.REPEATED.format(step=repeated[-1]))
        if self.settings.show_budget:
            parts.append(self.budget.status_line())
        return "\n".join(parts)
