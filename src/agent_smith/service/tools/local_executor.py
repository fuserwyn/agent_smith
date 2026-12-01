"""Tools act on the local disk under TESTBED_PATH (independent tool testing without Docker)."""

from __future__ import annotations

import os
import time

from agent_smith.service.tools.executor import Executor
from agent_smith.service.tools.process_runner import ProcessRunner


class LocalExecutor(Executor):
    kind = "local"

    def __init__(self, root: str):
        super().__init__()
        self.root = os.path.abspath(root)
        self.target = self.root

    def run(self, command, workdir=None, timeout=120, stdin=None):
        t0 = time.monotonic()
        res = ProcessRunner.run(["bash", "-c", command], timeout, stdin, cwd=workdir or self.root)
        self.log_op("run", f"(cd {workdir or self.root} && bash -c {self.quote(command)})", t0, res.exit_code,
                    res.stdout, res.stderr, len((stdin or "").encode()), res.timed_out)
        return res

    def read_text(self, path):
        t0 = time.monotonic()
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            self.log_op("read", f"open({path!r}).read()", t0, 1, "", str(exc))
            raise
        self.log_op("read", f"open({path!r}).read()", t0, 0, text)
        return text

    def write_text(self, path, content):
        t0 = time.monotonic()
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        self.log_op("write", f"open({path!r}, 'w').write(<{len(content.encode())} bytes>)", t0, 0,
                    stdin_bytes=len(content.encode()))

    def exists(self, path):
        return os.path.exists(path)

    def is_dir(self, path):
        return os.path.isdir(path)
