"""Pick the executor from the environment of the MCP server."""

from __future__ import annotations

import os
import sys
from typing import Optional

from agent_smith.service.tools.docker_executor import DockerExecutor
from agent_smith.service.tools.executor import Executor
from agent_smith.service.tools.local_executor import LocalExecutor
from agent_smith.service.tools.process_runner import ProcessRunner


class ExecutorFactory:
    @classmethod
    def from_env(cls) -> Executor:
        """SWEBENCH_CONTAINER -> docker; else TESTBED_PATH on disk; else the one running SWE-bench container."""
        container = os.environ.get("SWEBENCH_CONTAINER")
        root = os.environ.get("TESTBED_PATH", "/testbed")
        if container:
            return DockerExecutor(container, root)
        if not os.path.isdir(root):
            found = cls.running_swe_container()
            if found:
                print(f"[mcp_tools_swebench] SWEBENCH_CONTAINER not set: using running SWE-bench container {found}",
                      file=sys.stderr)
                return DockerExecutor(found, root)
        return LocalExecutor(root)

    @staticmethod
    def running_swe_container() -> Optional[str]:
        """The single running container started from a SWE-bench image, if there is exactly one."""
        res = ProcessRunner.run(["docker", "ps", "--format", "{{.ID}} {{.Image}}"], 15, None)
        if res.exit_code != 0:
            return None
        ids = [line.split()[0] for line in res.stdout.splitlines() if "sweb.eval" in line]
        return ids[0] if len(ids) == 1 else None
