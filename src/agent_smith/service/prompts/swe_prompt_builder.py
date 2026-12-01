"""System and task prompts of the SWE-bench agent; the text lives in repo/prompt_text/*.md (plain data)."""

from __future__ import annotations

from agent_smith.core.agent.prompt_template import PromptTemplate
from agent_smith.core.extraction.reply_format import ReplyFormat
from agent_smith.core.models.sandbox_config import SandboxConfig
from agent_smith.core.models.swebench_task_input import SWEBenchTaskInput
from agent_smith.core.sandbox.sandbox_manual import SandboxManual
from agent_smith.repo.prompt_template_repository import PromptTemplateRepository


class SwePromptBuilder:
    METHOD = PromptTemplateRepository.read("swe_method")
    EXAMPLE = PromptTemplateRepository.read("swe_example")
    MINIMAL = PromptTemplateRepository.read("swe_minimal")

    @classmethod
    def system(cls, config: SandboxConfig, mcp, repo_root: str = "/testbed", variant: str = "full") -> str:
        """``variant="minimal"`` drops the method section and the example (used for the ablation study)."""
        guidance = f"{cls.METHOD}\n\n{cls.EXAMPLE}" if variant == "full" else cls.MINIMAL
        return PromptTemplate.fill(PromptTemplateRepository.read("swe_system"), repo_root=repo_root,
                                   format_rules=ReplyFormat.FORMAT_RULES, manual=SandboxManual.build(config, mcp),
                                   guidance=guidance)

    @staticmethod
    def task(task: SWEBenchTaskInput, repo_root: str = "/testbed") -> str:
        hints = f"\n\n<hints>\n{task.hints_text.strip()}\n</hints>" if task.hints_text.strip() else ""
        return PromptTemplate.fill(PromptTemplateRepository.read("swe_task"), repo=task.repo or "unknown",
                                   repo_root=repo_root, problem_statement=task.problem_statement.strip(), hints=hints)
