"""Everything the agent loop needs to build an observation."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from agent_smith.core.sandbox.tool_call_record import ToolCallRecord


@dataclass
class ExecutionResult:
    """Everything the agent loop needs to build an observation."""

    status: str  # ok | error | syntax_error | security_error | timeout | memory | final_answer | crash | ...
    stdout: str = ""
    value: Optional[str] = None
    error: Optional[str] = None
    final_answer: Optional[str] = None
    is_final: bool = False
    truncated: bool = False
    state_reset: bool = False
    duration_s: float = 0.0
    tool_calls: List[ToolCallRecord] = field(default_factory=list)
    trace: Optional[Dict[str, Any]] = None  # line-by-line execution path (when tracing is enabled)

    def render(self) -> str:
        """Human/LLM readable observation text (notes are explicit, never silent)."""
        parts: List[str] = []
        if self.stdout:
            parts.append(self.stdout.rstrip("\n"))
        if self.value is not None:
            parts.append(f"Out: {self.value}")
        if self.error:
            parts.append(self.error)
        notes = self._notes()
        if not parts and not notes:
            parts.append("(code executed successfully, no output — use print() to see values)")
        return "\n".join(parts + notes)

    def _notes(self) -> List[str]:
        notes = []
        if self.truncated:
            notes.append("[NOTE] Printed output exceeded the sandbox limit and was truncated.")
        if self.status == "timeout":
            notes.append("[NOTE] Execution hit the timeout; the output above is PARTIAL.")
        if self.state_reset:
            notes.append("[NOTE] The sandbox process was restarted: all variables, imports and "
                         "definitions from previous steps are LOST. Re-define what you need.")
        if self.is_final:
            notes.append("[final_answer received]")
        return notes

    @property
    def idle(self) -> bool:
        """Ran fine but printed nothing, returned nothing and called no tool."""
        return self.status == "ok" and not self.stdout and self.value is None and not self.tool_calls
