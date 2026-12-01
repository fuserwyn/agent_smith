"""Is Docker usable from here (the moulinette validates both benchmarks in Docker)?"""

from __future__ import annotations

import functools
import os
import socket
import subprocess


class DockerProbe:
    @staticmethod
    @functools.lru_cache(maxsize=1)
    def host() -> str:
        if os.environ.get("DOCKER_HOST"):
            return os.environ["DOCKER_HOST"]
        try:
            out = subprocess.run(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
                                 capture_output=True, text=True, timeout=10)
            return out.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""

    @classmethod
    def running(cls) -> bool:
        """A socket file can outlive the daemon, so connect to it."""
        host = cls.host()
        if not host.startswith("unix://"):
            return bool(host)
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(0.5)
        try:
            sock.connect(host[7:])
            return True
        except OSError:
            return False
        finally:
            sock.close()
