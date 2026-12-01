"""Resident memory of another process."""

from __future__ import annotations

import subprocess


class ProcessMemory:
    @staticmethod
    def rss_kb(pid: int) -> int:
        """Resident memory of ``pid`` in KiB (Linux /proc, otherwise ``ps``)."""
        try:
            with open(f"/proc/{pid}/status") as fh:
                for line in fh:
                    if line.startswith("VmRSS:"):
                        return int(line.split()[1])
        except OSError:
            pass
        try:
            out = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True, timeout=2)
            return int(out.stdout.strip() or 0)
        except (OSError, ValueError, subprocess.SubprocessError):
            return 0
