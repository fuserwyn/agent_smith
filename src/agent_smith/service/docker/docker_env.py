"""Docker container lifecycle for SWE-bench tasks.

The container is started with ``--network none`` (the agent must not reach the
internet: AI-safety requirement) and labelled ``agent-smith=1`` so leftovers can
always be found and removed. ``close()`` is idempotent and is also registered
with ``atexit`` so the container is removed even on unexpected exits. For the exits
nothing can catch (``kill -9``), a separate reaper process (``container_reaper.py``)
removes the container once the agent's pid is gone, and every new run removes the
containers of agents that are no longer alive (``agent-smith.pid`` label).
"""

from __future__ import annotations

import atexit
import logging
import os
import re
import time
from typing import Optional

from agent_smith.core.docker.docker_error import DockerError
from agent_smith.core.docker.image_name import ImageName
from agent_smith.service.docker.container_cleanup import ContainerCleanup
from agent_smith.service.docker.docker_cli import DockerCli


class DockerEnv:
    log = logging.getLogger("agent_smith.docker")

    def __init__(self, image: str, instance_id: str, network: str = "none", platform: Optional[str] = None):
        self.image = ImageName.qualify(image)
        self.instance_id = instance_id
        self.network = network
        # SWE-bench images are x86_64 only; on Apple Silicon Docker runs them under emulation.
        self.platform = platform or os.environ.get("SWEBENCH_DOCKER_PLATFORM") or (
            "linux/amd64" if "x86_64" in image else None)
        safe = re.sub(r"[^a-zA-Z0-9_.-]", "-", instance_id)[:60]
        self.name = f"agent-smith-{safe}-{os.getpid()}-{int(time.time())}"
        self.container_id: Optional[str] = None
        atexit.register(self.close)

    def ensure_image(self, timeout: float = 3600) -> None:
        if DockerCli.run("image", "inspect", self.image, check=False, timeout=60).returncode == 0:
            return
        self.log.info("pulling %s (this can take a while)", self.image)
        DockerCli.run(*(["pull"] + (["--platform", self.platform] if self.platform else []) + [self.image]),
                      timeout=timeout)

    def start(self) -> str:
        ContainerCleanup.orphans()
        args = ["run", "-d", "--name", self.name, "--label", ContainerCleanup.LABEL,
                "--label", f"{ContainerCleanup.PID_LABEL}={os.getpid()}", "--network", self.network]
        if self.platform:
            args += ["--platform", self.platform]
        args += [self.image, "tail", "-f", "/dev/null"]
        self.container_id = DockerCli.run(*args, timeout=300).stdout.strip()
        ContainerCleanup.start_reaper(self.name)
        return self.name

    def close(self) -> None:
        if not self.container_id:
            return
        try:
            DockerCli.run("rm", "-f", self.name, timeout=60, check=False)
            self.log.info("removed container %s", self.name)
        except DockerError as exc:
            self.log.warning("could not remove container %s: %s", self.name, exc)
        self.container_id = None

    def __enter__(self) -> "DockerEnv":
        self.ensure_image()
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.close()
