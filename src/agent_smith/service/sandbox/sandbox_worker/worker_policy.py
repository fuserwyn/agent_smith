"""What sandboxed code may touch: attribute/name rules, removed builtins, the deny policy file."""

import json
import os


class WorkerPolicy:
    SANDBOX_FILENAME = "<sandbox>"
    # Dunder attributes that are harmless and commonly needed (class definitions,
    # super().__init__(), introspection of names). Everything else dunder is denied.
    SAFE_DUNDER_ATTRS = {
        "__init__", "__name__", "__doc__", "__qualname__", "__len__", "__str__", "__repr__",
        "__eq__", "__ne__", "__lt__", "__le__", "__gt__", "__ge__", "__hash__", "__iter__",
        "__next__", "__contains__", "__getitem__", "__setitem__", "__delitem__", "__call__",
        "__bool__", "__add__", "__sub__", "__mul__", "__truediv__", "__floordiv__", "__mod__",
        "__enter__", "__exit__", "__post_init__", "__neg__", "__abs__", "__radd__", "__rmul__",
    }
    SAFE_DUNDER_NAMES = {"__name__", "__doc__"}
    # Non-dunder attributes that expose interpreter internals (frames / code objects).
    FORBIDDEN_ATTRS = {
        "f_globals", "f_locals", "f_builtins", "f_back", "f_code", "tb_frame", "tb_next",
        "gi_frame", "gi_code", "cr_frame", "cr_code", "ag_frame", "ag_code", "co_code",
        "func_globals", "mro",
    }
    REMOVED_BUILTINS = {
        "eval", "exec", "compile", "input", "breakpoint", "globals", "locals", "vars",
        "help", "exit", "quit", "copyright", "credits", "license", "__loader__", "__spec__",
    }
    # Audit events carrying filesystem paths: event -> indices of path arguments.
    PATH_EVENTS = {
        "os.listdir": (0,), "os.scandir": (0,), "os.mkdir": (0,), "os.remove": (0,), "os.rmdir": (0,),
        "os.rename": (0, 1), "os.chmod": (0,), "os.chown": (0,), "os.truncate": (0,), "os.utime": (0,),
        "os.link": (0, 1), "os.symlink": (0, 1), "os.chdir": (0,), "os.chflags": (0,), "os.lchown": (0,),
        "os.mkfifo": (0,), "os.mknod": (0,), "os.listxattr": (0,), "os.getxattr": (0,),
        "os.setxattr": (0,), "os.removexattr": (0,), "shutil.copyfile": (0, 1), "shutil.copytree": (0, 1),
        "shutil.rmtree": (0,), "shutil.move": (0, 1), "glob.glob": (0,), "os.walk": (0,),
    }
    # Deny policy (data, next to this file): modules that must never be imported, even indirectly, unless
    # explicitly allowlisted, and audit events that are always denied. Fail closed: without it the worker stops.
    POLICY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "worker_policy.json")

    @staticmethod
    def load(path=POLICY_FILE):
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        modules, prefixes = data["hard_deny_modules"], data["denied_event_prefixes"]
        if not modules or not prefixes or not all(isinstance(x, str) and x for x in modules + prefixes):
            raise ValueError("invalid sandbox policy: %s" % path)
        return frozenset(modules), tuple(prefixes)

    @staticmethod
    def import_allowed(name, allowlist):
        """``math`` allows exactly math; ``math.*`` allows math and its sub-modules."""
        for entry in allowlist:
            if entry == name:
                return True
            if entry.endswith(".*"):
                base = entry[:-2]
                if name == base or name.startswith(base + "."):
                    return True
        return False

    @classmethod
    def is_forbidden_attr(cls, name):
        if name in cls.FORBIDDEN_ATTRS:
            return True
        return name.startswith("__") and name.endswith("__") and name not in cls.SAFE_DUNDER_ATTRS


WorkerPolicy.HARD_DENY_MODULES, WorkerPolicy.DENIED_EVENT_PREFIXES = WorkerPolicy.load()
