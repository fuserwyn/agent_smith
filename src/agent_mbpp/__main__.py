"""MBPP agent CLI (``python -m agent_mbpp``); the code is in ``agent_smith.view.cli.mbpp_cli``.

    uv run python -m agent_mbpp --task-file ../cache/mbpp_task.json --output ../cache/mbpp_solution.json \\
        --model-name "model/name" --provider-url "https://provider.api/v1"
"""

import sys

from agent_smith.view.cli.mbpp_cli import MbppCli

if __name__ == "__main__":
    sys.exit(MbppCli.main())
