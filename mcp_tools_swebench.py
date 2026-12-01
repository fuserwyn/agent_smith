"""MCP server with the mandatory SWE-bench tools, subject V.5 (the code is in
``agent_smith.view.mcp.swebench_mcp_server``).

Run (stdio, default):      python mcp_tools_swebench.py
Run (streamable HTTP):     python mcp_tools_swebench.py --http --port 8001

Environment:
  SWEBENCH_CONTAINER         container name/id -> tools act via `docker exec`
                             (unset -> tools act on the local filesystem)
  TESTBED_PATH               repository root (default /testbed)
  SWEBENCH_EVAL_SCRIPT_FILE  host path of the task's eval script (used by run_tests;
                             falls back to /eval.sh inside the container)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from agent_smith.view.mcp.swebench_mcp_server import SwebenchMcpServer  # noqa: E402

if __name__ == "__main__":
    SwebenchMcpServer.main()
