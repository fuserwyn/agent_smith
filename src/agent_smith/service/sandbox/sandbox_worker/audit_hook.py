"""``sys.addaudithook`` callback: filesystem confinement, denied modules and events."""

import os

from .worker_policy import WorkerPolicy


class AuditHook:
    def __init__(self, allowed_dirs, read_only_dirs, allowlist):
        self.allowed_dirs = allowed_dirs
        self.read_only_dirs = read_only_dirs
        self.allowlist = allowlist

    def __call__(self, event, args):
        if event == "open":
            self._check_open(args)
        elif event in WorkerPolicy.PATH_EVENTS:
            for i in WorkerPolicy.PATH_EVENTS[event]:
                if i < len(args) and not self._path_ok(args[i], write=event != "os.listdir"):
                    raise PermissionError("Sandbox: filesystem operation %s on %r is denied" % (event, args[i]))
        elif event == "import":
            self._check_import(args[0] or "")
        else:
            self._check_event(event)

    def _check_open(self, args):
        path, mode = args[0], args[1]
        write = isinstance(mode, str) and any(c in mode for c in "wax+")
        flags = args[2] if len(args) > 2 else 0
        if isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC):
            write = True
        if not self._path_ok(path, write):
            raise PermissionError("Sandbox: access to path %r is denied (allowed directories: %s)"
                                  % (path, ", ".join(self.allowed_dirs) or "none"))

    def _check_import(self, name):
        root = name.split(".")[0]
        if ((root in WorkerPolicy.HARD_DENY_MODULES or name in WorkerPolicy.HARD_DENY_MODULES)
                and not WorkerPolicy.import_allowed(name, self.allowlist)):
            raise ImportError("Sandbox: import of module '%s' is not allowed" % name)

    @staticmethod
    def _check_event(event):
        for prefix in WorkerPolicy.DENIED_EVENT_PREFIXES:
            if event.startswith(prefix):
                if event.startswith("socket."):
                    raise PermissionError("Sandbox: network access is disabled (%s)" % event)
                raise PermissionError("Sandbox: operation '%s' is not allowed" % event)

    def _path_ok(self, path, write):
        if isinstance(path, int):
            return False  # raw fds would expose the protocol channel
        if path is None:
            path = "."
        try:
            path = os.fsdecode(path)
        except TypeError:
            return False
        real = os.path.realpath(os.path.abspath(path))
        for d in self.allowed_dirs:
            if real == d or real.startswith(d.rstrip(os.sep) + os.sep):
                return True
        if not write:
            for d in self.read_only_dirs:
                if real == d or real.startswith(d + os.sep):
                    return True
        return False
