"""Solve one SWE-bench task.

Architecture choice (subject V.4, option b): the sandbox runs on the host and
the MCP tools bridge into the task's Docker container via ``docker exec``.
The container is removed when the agent finishes (also on errors / SIGTERM).
"""

from __future__ import annotations

import os
import tempfile
import time
from dataclasses import replace
from typing import Dict, Iterable, Optional

from agent_smith.core.agent.agent_settings import AgentSettings
from agent_smith.core.benchmark import Benchmark
from agent_smith.core.errors.input_error import InputError
from agent_smith.core.models.solution_output import SolutionOutput
from agent_smith.core.models.swebench_task_input import SWEBenchTaskInput
from agent_smith.repo.event_sink import EventSink
from agent_smith.repo.sandbox_config_repository import SandboxConfigRepository
from agent_smith.repo.task_repository import TaskRepository
from agent_smith.service.agent.code_agent import CodeAgent
from agent_smith.service.docker.docker_env import DockerEnv
from agent_smith.service.llm.llm_client_factory import LLMClientFactory
from agent_smith.service.prompts.swe_prompt_builder import SwePromptBuilder
from agent_smith.service.runner.mcp_server_launcher import McpServerLauncher
from agent_smith.service.runner.model_picker import ModelPicker
from agent_smith.service.runner.run_options import RunOptions
from agent_smith.service.sandbox.sandbox import Sandbox


class SweAgentService:
    REPO_ROOT = "/testbed"
    SETTINGS = AgentSettings(max_output_tokens_per_call=1500, observation_max_chars=7000, old_observation_chars=800,
                             keep_recent_steps=3, show_budget=True, safety_seconds=30.0)
    ABLATIONS = {
        "no-patch-check": "accept any final_answer, even one that is not a patch (no answer_validator)",
        "full-history": "keep every old observation at full length (no compression of steps older than 3)",
        "no-budget": "no budget line (iterations/tokens/time left) after each observation",
    }

    def __init__(self, options: RunOptions, events: EventSink, started: float):
        self.options = options
        self.events = events
        self.started = started
        self.mcp = None
        self.config = None
        self.limits = None

    @classmethod
    def settings_for(cls, ablations: Iterable[str]) -> AgentSettings:
        settings = replace(cls.SETTINGS)
        if "full-history" in ablations:
            settings.old_observation_chars = settings.observation_max_chars
        if "no-budget" in ablations:
            settings.show_budget = False
        return settings

    def solve(self, raw: Dict, task_error: Optional[str]) -> SolutionOutput:
        if task_error:
            raise InputError(task_error)
        task = SWEBenchTaskInput.model_validate(raw)
        self.config = SandboxConfigRepository.load(self.options.sandbox_config)
        self.limits = Benchmark.SWEBENCH_LIMITS.capped(self.options.max_iterations)
        llm = LLMClientFactory.build(*ModelPicker.pick(self.options.model_name, self.options.provider_url,
                                                       Benchmark.SWE_BENCH),
                                     use_fallbacks=self.options.fallback, on_event=self.events.emit)
        docker = DockerEnv(task.docker_image, task.instance_id, network="bridge" if self.options.keep_network else "none")
        self.events.emit("docker_pull", {"image": task.docker_image})
        docker.ensure_image()
        # The clock starts once the image is available locally (pulling is infrastructure, not agent work).
        self.started = time.monotonic()
        try:
            container = docker.start()
            self.events.emit("docker_started", {"container": container, "image": task.docker_image})
            return self._with_tools(task, llm, container)
        finally:
            docker.close()
            self.events.emit("docker_removed", {"container": docker.name})

    def _with_tools(self, task: SWEBenchTaskInput, llm, container: str) -> SolutionOutput:
        with tempfile.TemporaryDirectory(prefix="agent-swe-") as tmp:
            eval_path = TaskRepository.save_text(os.path.join(tmp, "eval.sh"), task.eval_script)
            self.mcp = McpServerLauncher.client(self.options, "mcp_tools_swebench.py", {
                "SWEBENCH_CONTAINER": container, "TESTBED_PATH": self.REPO_ROOT, "SWEBENCH_EVAL_SCRIPT_FILE": eval_path})
            with self.mcp.connect():
                self.events.emit("mcp_connected", self.mcp.describe())
                return self._run_agent(task, llm)

    def _run_agent(self, task: SWEBenchTaskInput, llm) -> SolutionOutput:
        config, ablations = self.config, self.options.ablation
        with Sandbox(config, self.mcp, event_hook=self.events.emit, trace_execution=bool(self.options.trace_file)) as sb:
            agent = CodeAgent(llm, sb, SwePromptBuilder.system(config, self.mcp, self.REPO_ROOT, self.options.prompt_variant),
                              self.limits, Benchmark.SWE_BENCH,
                              task.instance_id, settings=self.settings_for(ablations), events=self.events,
                              fallback_answer=self.current_patch, started=self.started,
                              answer_validator=None if "no-patch-check" in ablations else self.patch_only)
            output = agent.run(SwePromptBuilder.task(task, self.REPO_ROOT))
            if agent.interrupted:
                raise KeyboardInterrupt
            return output

    def current_patch(self) -> str:
        """Fallback answer: the diff of the repository right now (empty when there is none)."""
        if "get_patch" not in self.mcp.tool_names():
            return ""
        out = self.mcp.call_tool("get_patch", {})
        return "" if out.is_error or "diff --git" not in out.text else out.text

    @staticmethod
    def patch_only(answer: str) -> Optional[str]:
        if "diff --git" in answer:
            return None
        return ("the final answer must be the git patch, not a description. "
                "Call final_answer(get_patch()) (check first that get_patch() is not empty).")
