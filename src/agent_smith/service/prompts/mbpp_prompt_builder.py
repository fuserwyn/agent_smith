"""System and task prompts of the MBPP agent. The tool documentation is generated from the MCP server."""

from __future__ import annotations

from agent_smith.core.extraction.reply_format import ReplyFormat
from agent_smith.core.models.mbpp_task_input import MBPPTaskInput
from agent_smith.core.models.sandbox_config import SandboxConfig
from agent_smith.core.sandbox.sandbox_manual import SandboxManual


class MbppPromptBuilder:
    METHOD_WITH_TESTS = '''Your FIRST reply must already test and submit. Always use exactly this pattern
(the example solves another task: write the Thought and the function for YOUR task):
Thought: <one sentence: the idea of your solution>.
```python
import json
code = r"""
from collections import Counter
def most_common(xs):
    return Counter(xs).most_common(1)[0][0]
"""
result = json.loads(run_tests(code))
print(result["output"])
if result["success"]:
    final_answer(code)
```<end_code>
Never reply with only a function definition: it is not tested and not submitted.
If the tests fail, read got/expected, fix the code and use the same pattern again.'''
    METHOD_WITHOUT_TESTS = "Define the function, check it with a few asserts, then call final_answer(code_string)."
    RULES = """Rules:
- `code` is a string with the complete standalone solution: needed imports + the function with the EXACT name and
  parameters requested. No prints, no tests, no input() inside it. Use only the allowed imports.
- One extra hidden test exists: implement the general behaviour described, never hard-code test values.
- final_answer receives the solution source code as a string.
- Keep the Thought to one sentence."""

    @classmethod
    def system(cls, config: SandboxConfig, mcp) -> str:
        tools = {t.name for t in mcp.tools} if mcp else set()
        method = cls.METHOD_WITH_TESTS if "run_tests" in tools else cls.METHOD_WITHOUT_TESTS
        return (f"You are an expert Python programmer. You solve a programming task by writing code in a sandbox.\n\n"
                f"{ReplyFormat.FORMAT_RULES}\n\n{SandboxManual.build(config, mcp, compact=True)}\n\n"
                f"{method}\n\n{cls.RULES}")

    @staticmethod
    def task(task: MBPPTaskInput) -> str:
        tests = "\n".join(task.test_list) or "(none given)"
        imports = ("\nTest imports:\n" + "\n".join(task.test_imports)) if task.test_imports else ""
        return (f"Task: {task.task_definition}\n"
                f"Required signature: {task.function_definition}\n"
                f"Public tests (run_tests checks these):\n{tests}{imports}")
