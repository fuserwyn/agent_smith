"""SWE-bench agent CLI (``python -m agent_swebench``); the code is in ``agent_smith.view.cli.swebench_cli``.

    uv run python -m agent_swebench --task-file ../cache/task.json --output ../cache/solution.json \\
        --model-name "model/name" --provider-url "https://provider.api/v1"    (see README, Instructions)
"""

import sys

from agent_smith.view.cli.swebench_cli import SwebenchCli

if __name__ == "__main__":
    sys.exit(SwebenchCli.main())
