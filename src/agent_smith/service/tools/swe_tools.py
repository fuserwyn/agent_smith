"""The mandatory SWE-bench tools (subject V.5), as plain Python methods.

They are wrapped by ``mcp_tools_swebench.py`` but have no dependency on MCP or
on the agent loop, so they can be tested independently. Every truncation is announced explicitly in the output.
"""

from __future__ import annotations

from typing import Optional

from agent_smith.service.tools.executor import Executor
from agent_smith.service.tools.swe_file_tools import SweFileTools
from agent_smith.service.tools.swe_run_tools import SweRunTools
from agent_smith.service.tools.swe_search_tools import SweSearchTools


class SWEBenchTools(SweFileTools, SweSearchTools, SweRunTools):
    def __init__(self, executor: Executor, eval_script: Optional[str] = None):
        self.ex = executor
        self.eval_script = eval_script
        self.details: dict = {}  # provenance of the last call's inputs (reported in MCP _meta)
