"""Tools act inside the task container through ``docker exec``."""

from __future__ import annotations

import time

from agent_smith.service.tools.executor import Executor
from agent_smith.service.tools.process_runner import ProcessRunner


class DockerExecutor(Executor):
    kind = "docker"
    CONDA_ACTIVATE = "source /opt/miniconda3/bin/activate testbed >/dev/null 2>&1 || true"

    def __init__(self, container: str, root: str = "/testbed"):
        super().__init__()
        self.container = container
        self.target = container
        self.root = root

    def run(self, command, workdir=None, timeout=120, stdin=None):
        argv = ["docker", "exec"] + (["-i"] if stdin is not None else []) + [
            "-w", workdir or self.root, self.container, "bash", "-c", f"{self.CONDA_ACTIVATE}; {command}"]
        t0 = time.monotonic()
        res = ProcessRunner.run(argv, timeout, stdin)
        shown = f"docker exec -w {workdir or self.root} {self.container} bash -c {self.quote(command)}"
        self.log_op("run", shown, t0, res.exit_code, res.stdout, res.stderr, len((stdin or "").encode()), res.timed_out)
        return res

    def read_text(self, path):
        t0 = time.monotonic()
        res = ProcessRunner.run(["docker", "exec", self.container, "cat", path], 60, None)
        self.log_op("read", f"docker exec {self.container} cat {path}", t0, res.exit_code, res.stdout, res.stderr)
        if res.exit_code != 0:
            raise FileNotFoundError(res.stderr.strip() or f"cannot read {path}")
        return res.stdout

    def write_text(self, path, content):
        t0 = time.monotonic()
        res = ProcessRunner.run(["docker", "exec", "-i", self.container, "bash", "-c",
                                 f'mkdir -p "$(dirname {self.quote(path)})" && cat > {self.quote(path)}'], 60, content)
        self.log_op("write", f"docker exec -i {self.container} bash -c 'cat > {path}'  < {len(content.encode())} bytes",
                    t0, res.exit_code, res.stdout, res.stderr, len(content.encode()))
        if res.exit_code != 0:
            raise OSError(res.stderr.strip() or f"cannot write {path}")
