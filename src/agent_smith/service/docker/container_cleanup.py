"""Remove task containers left behind: by label, by dead agent pid, and by a reaper process (kill -9)."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from agent_smith.service.docker.docker_cli import DockerCli


class ContainerCleanup:
    LABEL = "agent-smith=1"
    PID_LABEL = "agent-smith.pid"
    REAPER = Path(__file__).with_name("container_reaper.py")
    log = logging.getLogger("agent_smith.docker")

    @classmethod
    def leftovers(cls) -> int:
        """Remove every container carrying our label (used by tests / after crashes)."""
        ids = DockerCli.run("ps", "-aq", "--filter", f"label={cls.LABEL}", check=False).stdout.split()
        for cid in ids:
            DockerCli.run("rm", "-f", cid, check=False)
        return len(ids)

    @classmethod
    def orphans(cls) -> int:
        """Remove our containers whose agent process is gone (left by a crash before the reaper could act)."""
        out = DockerCli.run("ps", "-a", "--filter", f"label={cls.LABEL}", "--format",
                            f'{{{{.Names}}}} {{{{.Label "{cls.PID_LABEL}"}}}}', check=False, timeout=60).stdout
        removed = 0
        for line in out.splitlines():
            name, _, pid = line.partition(" ")
            if pid.strip().isdigit() and not cls.alive(int(pid)):
                DockerCli.run("rm", "-f", name, check=False, timeout=60)
                removed += 1
        return removed

    @classmethod
    def start_reaper(cls, name: str) -> None:
        """Watch this process from outside: if it dies without cleaning up (kill -9), remove the container."""
        try:
            subprocess.Popen([sys.executable, str(cls.REAPER), str(os.getpid()), name], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
                             close_fds=True)
        except OSError as exc:  # the atexit cleanup still covers normal exits
            cls.log.warning("could not start the container reaper: %s", exc)

    @staticmethod
    def alive(pid: int) -> bool:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:  # exists, owned by someone else
            return True
        return True
