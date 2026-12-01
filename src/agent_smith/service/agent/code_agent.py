"""The agent loop: Thought -> Code -> Observation, until final_answer().

    while budget allows:
        response   = LLM(messages)                       # Thought + code
        extraction = extract(response)                   # any supported format -> Python
        result     = sandbox.execute(extraction.code)    # tools are proxied to MCP
        if result.is_final: break                        # final_answer() was called
        messages  += [assistant(response), user("Observation: ...")]

Every step is recorded as a StepMetrics; the run produces a SolutionOutput.
"""

from __future__ import annotations

import logging
import time
from typing import Callable, List, Optional, Tuple

from agent_smith.core.agent.agent_settings import AgentSettings
from agent_smith.core.agent.budget import Budget
from agent_smith.core.agent.observation_text import ObservationText
from agent_smith.core.extraction.code_extractor import CodeExtractor
from agent_smith.core.extraction.extraction import Extraction
from agent_smith.core.extraction.reply_format import ReplyFormat
from agent_smith.core.llm.chat_result import ChatResult
from agent_smith.core.llm.llm_error import LLMError
from agent_smith.core.llm.token_estimator import TokenEstimator
from agent_smith.core.models.limits import Limits
from agent_smith.core.models.solution_output import SolutionOutput
from agent_smith.core.models.step_metrics import StepMetrics
from agent_smith.core.sandbox.execution_result import ExecutionResult
from agent_smith.repo.event_sink import EventSink
from agent_smith.service.agent.message_builder import MessageBuilder
from agent_smith.service.agent.observation_builder import ObservationBuilder


class CodeAgent:
    log = logging.getLogger("agent_smith.agent")

    def __init__(self, llm, sandbox, system_prompt: str, limits: Limits, benchmark: str, task_id: str,
                 settings: Optional[AgentSettings] = None, events: Optional[EventSink] = None,
                 fallback_answer: Optional[Callable[[], Optional[str]]] = None, started: Optional[float] = None,
                 answer_validator: Optional[Callable[[str], Optional[str]]] = None,
                 cancel: Optional[Callable[[], bool]] = None):
        self.llm, self.sandbox, self.system_prompt = llm, sandbox, system_prompt
        self.limits, self.benchmark, self.task_id = limits, benchmark, task_id
        self.settings = settings or AgentSettings()
        self.events = events or EventSink()
        self.fallback_answer = fallback_answer
        # Returns an error message when a final answer is not acceptable (the loop then continues).
        self.answer_validator = answer_validator
        # cooperative stop (e.g. a Stop button of a UI): checked before each LLM call and before running its code
        self.cancel = cancel
        self.budget = Budget(limits, started=started or time.monotonic(), safety_seconds=self.settings.safety_seconds)
        self.steps: List[StepMetrics] = []
        self.messages = MessageBuilder(system_prompt, self.settings)
        self.history = self.messages.history
        self.observations = ObservationBuilder(self.settings, self.budget, self.steps)
        self.interrupted = False
        self.loop_streak = 0  # consecutive exact repeats: raises the sampling temperature to break the loop
        self.known_tools = [t.name for t in sandbox.mcp.tools] if sandbox.mcp else []
        self.solution: Optional[str] = None
        self.success = False
        self.error: Optional[str] = None

    # ------------------------------------------------------------------ run
    def run(self, task_prompt: str, attachments: Optional[List[dict]] = None) -> SolutionOutput:
        self.messages.attachments = list(attachments or [])
        self.events("run_start", {"benchmark": self.benchmark, "task_id": self.task_id,
                                  "limits": self.limits.model_dump(), "system_prompt": self.system_prompt,
                                  "task_prompt": task_prompt, "model": self.llm.primary.provider.model,
                                  "api_url": self.llm.primary.provider.base_url, "tools": self.known_tools})
        try:
            while self._step(task_prompt):
                pass
        except KeyboardInterrupt:
            self.interrupted = True
            self.error = "interrupted (KeyboardInterrupt)"
            self.events("interrupted", {})
        self._apply_fallback()
        return self._output()

    def _step(self, task_prompt: str) -> bool:
        """One Thought -> Code -> Observation cycle; False: the run is over."""
        if self._cancelled(self.budget.iterations):
            return False
        request = self._prepare(task_prompt)
        if request is None:
            return False
        step_no = self.budget.iterations + 1
        chat = self._ask(request[0], request[1], step_no)
        if chat is None or self._cancelled(step_no):  # no code that arrived after Stop runs (tokens are counted)
            return False
        return self._handle_reply(chat, step_no)

    def _cancelled(self, step: int) -> bool:
        if self.cancel is None or not self.cancel():
            return False
        self.error = "stopped by the user"
        self.events("cancelled", {"step": step})
        return True

    # ------------------------------------------------------------------ LLM
    def _prepare(self, task_prompt: str) -> Optional[Tuple[list, int]]:
        """The messages of the next request and their estimated size, or None when the budget forbids it."""
        messages = self.messages.build(task_prompt)
        estimate = self._estimate(messages)
        ok, reason = self.budget.can_start_step(estimate)
        if not ok and "input-token" in reason:
            messages = self.messages.build(task_prompt, compact_all=True)
            estimate = self._estimate(messages)
            ok, reason = self.budget.can_start_step(estimate)
        if not ok:
            self.error = f"stopped before final_answer: {reason}"
            self.events("budget_stop", {"reason": reason, **self.budget.snapshot()})
            return None
        return messages, estimate

    def _estimate(self, messages: list) -> int:
        return int(TokenEstimator.messages(messages) * self.settings.input_estimate_margin)

    def _ask(self, messages: list, estimate: int, step_no: int) -> Optional[ChatResult]:
        max_tokens = max(1, min(self.settings.max_output_tokens_per_call, self.budget.output_left()))
        self.events("llm_request", {"step": step_no, "messages": len(messages), "estimated_input_tokens": estimate,
                                    "max_tokens": max_tokens, "delivered": messages[-1]["content"],
                                    "compacted_steps": self.messages.compacted(messages)})
        try:
            chat = self.llm.chat(messages, max_tokens=max_tokens,
                                 stop=self.settings.stop_sequences or ReplyFormat.STOP_SEQUENCES,
                                 deadline=self.budget.deadline,
                                 temperature=min(1.0, 0.4 * self.loop_streak) if self.loop_streak else None)
        except LLMError as exc:
            self.error = f"LLM failure: {exc}"
            self.events("llm_error", {"step": step_no, "error": str(exc)[:500]})
            return None
        self.budget.record(chat.input_tokens, chat.output_tokens, chat.requests)
        self.events("llm_response", {"step": step_no, "text": chat.text, "input_tokens": chat.input_tokens,
                                     "output_tokens": chat.output_tokens, "request_time_ms": chat.request_time_ms,
                                     "retries": chat.retries, "finish_reason": chat.finish_reason})
        return chat

    # ------------------------------------------------------------------ reply
    def _handle_reply(self, chat: ChatResult, step_no: int) -> bool:
        extraction = self._extract(chat, step_no)
        code = extraction.code or ""
        previous = next((st for st in reversed(self.steps[-6:]) if code and st.sandbox_input == code), None)
        if extraction.found and previous is not None:
            self._skip_repeat(chat, step_no, code, previous)  # running it again cannot give new information
            return True
        self.loop_streak = 0
        result: Optional[ExecutionResult] = None
        if extraction.found:
            ran = self._execute(chat, code, extraction, step_no)
            if ran is None:
                return False
            result, observation = ran
        else:
            observation = "\n".join([f"[NOTE] {n}" for n in extraction.notes] + [ReplyFormat.NO_CODE_FEEDBACK])
        # Without a code block nothing ran, but the feedback the LLM receives is still logged so the
        # trace shows that the agent told the model what went wrong.
        self._record_step(step_no, chat, code, observation)
        self.events("budget", self.budget.snapshot())
        return self._conclude(chat, extraction, result, observation, step_no)

    def _extract(self, chat: ChatResult, step_no: int) -> Extraction:
        extraction = CodeExtractor.extract(chat.text, self.known_tools, complete=chat.finish_reason != "length")
        if chat.finish_reason == "length":  # cut by the output limit: say so, or the model retries the same way
            extraction.notes.append(ObservationText.CUT_OFF.format(tokens=chat.output_tokens))
        self.events("extraction", {"step": step_no, "format": extraction.format, "code": extraction.code or "",
                                   "notes": extraction.notes})
        return extraction

    def _skip_repeat(self, chat: ChatResult, step_no: int, code: str, previous: StepMetrics) -> None:
        observation = ObservationText.loop_notice(previous.step, previous.sandbox_output)
        self.loop_streak += 1
        self.events("loop_detected", {"step": step_no, "repeat_of": previous.step, "hint": observation,
                                      "next_temperature": min(1.0, 0.4 * self.loop_streak)})
        self._record_step(step_no, chat, code, observation)
        self.events("budget", self.budget.snapshot())
        end = "" if ReplyFormat.END_CODE in chat.text else ReplyFormat.END_CODE
        self.history.append(((chat.text.rstrip() or "(empty response)") + end, observation))
        self.events("observation", {"step": step_no, "text": observation})

    def _execute(self, chat: ChatResult, code: str, extraction: Extraction,
                 step_no: int) -> Optional[Tuple[ExecutionResult, str]]:
        """Run the code; None when it raised SystemExit (the agent stops)."""
        self.events("sandbox_start", {"step": step_no, "code": code})
        try:
            result = self.sandbox.execute(code)
        except SystemExit as exc:
            self.error = f"sandboxed code raised SystemExit({exc.code!r}); agent stopped"
            self._record_step(step_no, chat, code, self.error)
            self.events("sandbox_end", {"step": step_no, "status": "system_exit", "output": self.error})
            return None
        observation = self.observations.build(extraction.notes, result, code)
        self.events("sandbox_end", {"step": step_no, "status": result.status, "output": observation,
                                    "duration_s": round(result.duration_s, 3), "is_final": result.is_final,
                                    "stdout": result.stdout, "value": result.value, "error": result.error,
                                    "trace": result.trace})
        return result, observation

    def _conclude(self, chat: ChatResult, extraction: Extraction, result: Optional[ExecutionResult],
                  observation: str, step_no: int) -> bool:
        """Accept a final answer (False: done) or append the step to the history (True: continue)."""
        final = result is not None and result.is_final
        rejection = self.answer_validator(result.final_answer or "") if final and self.answer_validator else None
        if rejection:
            observation += f"\n[REJECTED final_answer] {rejection}"
            self.events("final_answer_rejected", {"step": step_no, "reason": rejection})
            self.steps[-1].sandbox_output = observation
        elif final:
            self.solution = result.final_answer or ""
            self.success = bool(self.solution.strip())
            if not self.success:
                self.error = "final_answer was called with an empty answer"
            self.events("final_answer", {"step": step_no, "answer": self.solution})
            return False
        # Some providers reject an empty assistant message: keep an explicit placeholder.
        assistant = chat.text.rstrip() or "(empty response)"
        if extraction.format.startswith("python_block") and ReplyFormat.END_CODE not in assistant:
            assistant += ReplyFormat.END_CODE
        self.history.append((assistant, observation))
        self.events("observation", {"step": step_no, "text": observation})
        return True

    # ------------------------------------------------------------------ outcome
    def _record_step(self, step_no: int, chat: ChatResult, code: str, sandbox_output: str) -> None:
        self.steps.append(StepMetrics(
            step=step_no, input_tokens=chat.input_tokens, output_tokens=chat.output_tokens,
            request_time_ms=round(chat.request_time_ms, 2), api_url=chat.api_url, model_name=chat.model_name,
            llm_output=chat.text, sandbox_input=code, sandbox_output=sandbox_output, retries=chat.retries,
        ))

    def _apply_fallback(self) -> None:
        if self.solution is not None:
            return
        self.solution = ""
        if self.fallback_answer is None:
            return
        try:
            self.solution = self.fallback_answer() or ""
        except Exception as exc:  # noqa: BLE001 - best effort
            self.log.warning("fallback answer failed: %s", exc)
        if self.solution:
            self.error = (self.error or "no final_answer") + "; submitted best available candidate"
            self.events("fallback_answer", {"answer": self.solution})

    def _output(self) -> SolutionOutput:
        output = SolutionOutput(
            task_id=str(self.task_id), benchmark=self.benchmark, success=self.success, solution=self.solution or "",
            iterations=len(self.steps), total_requests=self.llm.total_requests,
            total_input_tokens=sum(s.input_tokens for s in self.steps),
            total_output_tokens=sum(s.output_tokens for s in self.steps),
            total_time_seconds=round(self.budget.elapsed(), 3), steps=self.steps,
            system_prompt=self.system_prompt, error=self.error)
        self.events("run_end", {"success": self.success, "error": self.error, "solution": self.solution,
                                "total_time_seconds": output.total_time_seconds, **self.budget.snapshot()})
        return output
