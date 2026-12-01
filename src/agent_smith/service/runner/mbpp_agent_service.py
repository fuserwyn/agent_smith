"""Solve one MBPP task: MCP server with run_tests, sandbox, agent loop."""

from __future__ import annotations

import os
import tempfile
from typing import Dict, Optional

from agent_smith.core.agent.agent_settings import AgentSettings
from agent_smith.core.benchmark import Benchmark
from agent_smith.core.errors.input_error import InputError
from agent_smith.core.models.mbpp_task_input import MBPPTaskInput
from agent_smith.core.models.solution_output import SolutionOutput
from agent_smith.core.tools.mbpp_report import MbppReport
from agent_smith.repo.event_sink import EventSink
from agent_smith.repo.sandbox_config_repository import SandboxConfigRepository
from agent_smith.repo.task_repository import TaskRepository
from agent_smith.service.agent.code_agent import CodeAgent
from agent_smith.service.llm.llm_client_factory import LLMClientFactory
from agent_smith.service.prompts.mbpp_prompt_builder import MbppPromptBuilder
from agent_smith.service.runner.mcp_server_launcher import McpServerLauncher
from agent_smith.service.runner.model_picker import ModelPicker
from agent_smith.service.runner.run_options import RunOptions
from agent_smith.service.sandbox.sandbox import Sandbox


class MbppAgentService:
    SETTINGS = AgentSettings(
        # 1,500 output tokens for the whole task: one rambling reply may not eat more than a third of it
        # (a full test-and-submit answer is ~150-250 tokens).
        max_output_tokens_per_call=500,
        observation_max_chars=1500,
        old_observation_chars=400,
        keep_recent_steps=2,
        safety_seconds=10.0,
        idle_hint=("Nothing was tested or submitted. Put the full solution in a string `code`, call "
                   "result = json.loads(run_tests(code)), print(result['output']), and if result['success'] call "
                   "final_answer(code) — in ONE block."),
    )

    def __init__(self, options: RunOptions, events: EventSink, started: float):
        self.options = options
        self.events = events
        self.started = started
        self.config = None
        self.limits = None

    @staticmethod
    def best_candidate(sandbox: Sandbox) -> Optional[str]:
        """Fallback when final_answer was never called: last code that passed run_tests, else the last tried."""
        tried = [c for c in sandbox.tool_log if c.name == "run_tests" and isinstance(c.args.get("code"), str)]
        passed = [c for c in tried if MbppReport.passed(c.result)]
        pick = (passed or tried or [None])[-1]
        return pick.args["code"] if pick else None

    def solve(self, raw: Dict, task_error: Optional[str]) -> SolutionOutput:
        if task_error:
            raise InputError(task_error)
        task = MBPPTaskInput.model_validate(raw)
        self.config = SandboxConfigRepository.load(self.options.sandbox_config)
        self.limits = Benchmark.MBPP_LIMITS.capped(self.options.max_iterations)
        llm = LLMClientFactory.build(*ModelPicker.pick(self.options.model_name, self.options.provider_url,
                                                       Benchmark.MBPP),
                                     use_fallbacks=self.options.fallback, on_event=self.events.emit)
        with tempfile.TemporaryDirectory(prefix="agent-mbpp-") as tmp:
            task_path = TaskRepository.save_text(os.path.join(tmp, "task.json"), task.model_dump_json())
            mcp = McpServerLauncher.client(self.options, "mcp_tools_mbpp.py", {TaskRepository.MBPP_TASK_ENV: task_path})
            with mcp.connect():
                self.events.emit("mcp_connected", mcp.describe())
                return self._run_agent(task, llm, mcp)

    def _run_agent(self, task: MBPPTaskInput, llm, mcp) -> SolutionOutput:
        config, limits = self.config, self.limits
        with Sandbox(config, mcp, event_hook=self.events.emit, trace_execution=bool(self.options.trace_file)) as sandbox:
            agent = CodeAgent(llm, sandbox, MbppPromptBuilder.system(config, mcp), limits, Benchmark.MBPP,
                              str(task.task_id), settings=self.SETTINGS, events=self.events,
                              fallback_answer=lambda: self.best_candidate(sandbox), started=self.started)
            output = agent.run(MbppPromptBuilder.task(task))
            if agent.interrupted:
                raise KeyboardInterrupt
            return output
