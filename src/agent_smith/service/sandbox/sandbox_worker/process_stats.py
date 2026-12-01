"""Memory of the worker process itself."""

import sys


class ProcessStats:
    @staticmethod
    def apply_memory_limit(limit_mb):
        try:
            import resource
            if sys.platform.startswith("linux"):
                # RLIMIT_AS counts virtual memory: add the interpreter's current footprint.
                with open("/proc/self/status") as fh:
                    vm_kb = next(int(line.split()[1]) for line in fh if line.startswith("VmSize:"))
                limit = vm_kb * 1024 + limit_mb * 1024 * 1024
                resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        except Exception:
            pass  # host-side RSS watchdog still enforces the limit

    @staticmethod
    def current_rss_kb():
        try:
            with open("/proc/self/status") as fh:
                return next(int(line.split()[1]) for line in fh if line.startswith("VmRSS:"))
        except Exception:
            try:
                import resource
                rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                return rss // 1024 if sys.platform == "darwin" else rss
            except Exception:
                return 0
