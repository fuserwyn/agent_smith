"""MCP server with MBPP tools (the code is in ``agent_smith.view.mcp.mbpp_mcp_server``).

Run (stdio, default):      python mcp_tools_mbpp.py
Run (streamable HTTP):     python mcp_tools_mbpp.py --http --port 8000   -> http://127.0.0.1:8000/mcp

Task context comes from the environment: ``MBPP_TASK_FILE`` = path to the task
JSON dumped by the moulinette. Without it, ``run_tests`` needs an explicit ``test_list``.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from agent_smith.view.mcp.mbpp_mcp_server import MbppMcpServer  # noqa: E402

if __name__ == "__main__":
    MbppMcpServer.main()
