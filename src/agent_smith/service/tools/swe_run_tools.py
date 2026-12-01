"""SWE-bench execution tools: run_tests, get_patch, run_command (stdout, stderr and exit code)."""

from __future__ import annotations

import os
from typing import Optional, Tuple

from agent_smith.core.tools.test_output_summary import TestOutputSummary
from agent_smith.core.tools.text_truncator import TextTruncator
from agent_smith.service.tools.swe_limits import SweLimits


class SweRunTools:
    """Mixin of :class:`SWEBenchTools`; ``self.ex`` is the executor, ``self.eval_script`` the task's script."""

    def run_tests(self) -> str:
        self.details = {}
        cmd = self._eval_command()
        if cmd is None:
            return ("Error: no evaluation script configured (set SWEBENCH_EVAL_SCRIPT_FILE or provide /eval.sh). "
                    "Use run_command('python -m pytest <test file>') to run tests directly.")
        res = self.ex.run(cmd, timeout=float(os.environ.get("SWEBENCH_TEST_TIMEOUT", "600")))
        output = res.stdout + ("\n" + res.stderr if res.stderr.strip() else "")
        if SweLimits.START_TEST_OUTPUT in output:
            output = output.split(SweLimits.START_TEST_OUTPUT, 1)[1].split(SweLimits.END_TEST_OUTPUT, 1)[0]
        return (f"{res.status_header()}\n{TestOutputSummary.summarize(output)}\n--- test output (tail) ---\n"
                f"{TextTruncator.middle(output.strip(), 8000)}")

    def _eval_command(self) -> Optional[str]:
        """The command running the task's eval script (and where it came from, in ``details``)."""
        if self.eval_script:
            self.ex.write_text("/tmp/agent_eval.sh", self.eval_script)
            self.details = {"source": "eval_script field of the SWE-bench task.json (dumped by the moulinette, "
                                      "passed to the server via SWEBENCH_EVAL_SCRIPT_FILE); copied to /tmp/agent_eval.sh",
                            "script": self.eval_script[:6000]}
            return "bash /tmp/agent_eval.sh 2>&1"  # keep stdout/stderr order: markers are printed by `set -x`
        if self.ex.exists("/eval.sh"):
            self.details = {"source": "/eval.sh found inside the container (SWE-bench harness location)"}
            return "bash /eval.sh 2>&1"
        return None

    def get_patch(self) -> str:
        res = self.ex.run("git -c core.fileMode=false diff", workdir=self.ex.root, timeout=60)
        if res.exit_code != 0:
            return f"Error: git diff failed: {res.stderr.strip()}"
        return res.stdout

    def run_command(self, command: str, workdir: Optional[str] = None, timeout: int = 120) -> str:
        wd = self.ex.resolve(workdir) if workdir else self.ex.root
        res = self.ex.run(command, workdir=wd, timeout=min(int(timeout or 120), 600))
        return (res.status_header() + f"\nstdout:\n{TextTruncator.middle(res.stdout, 8000)}"
                f"\nstderr:\n{TextTruncator.middle(res.stderr, 4000)}")
