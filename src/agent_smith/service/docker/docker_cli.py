"""The ``docker`` command line."""

from __future__ import annotations

import subprocess

from agent_smith.core.docker.docker_error import DockerError


class DockerCli:
    @staticmethod
    def run(*args: str, timeout: float = 120, check: bool = True) -> subprocess.CompletedProcess:
        try:
            proc = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
        except FileNotFoundError as exc:
            raise DockerError("docker CLI not found") from exc
        except subprocess.TimeoutExpired as exc:
            raise DockerError(f"docker {args[0]} timed out after {timeout}s") from exc
        if check and proc.returncode != 0:
            raise DockerError(f"docker {' '.join(args[:2])} failed: {proc.stderr.strip()[:500]}")
        return proc
