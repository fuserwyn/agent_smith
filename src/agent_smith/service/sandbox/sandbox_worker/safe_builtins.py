"""The builtins of sandboxed code: dangerous ones removed, import and the getattr family guarded."""

import builtins
import types

from .module_proxy import ModuleProxy
from .security_violation import SecurityViolation
from .tool_error import ToolError
from .worker_policy import WorkerPolicy


class SafeBuiltins:
    def __init__(self, allowlist):
        self.allow = allowlist

    def build(self):
        safe = {k: v for k, v in vars(builtins).items() if k not in WorkerPolicy.REMOVED_BUILTINS}
        safe.update(__import__=self.guarded_import, getattr=self.safe_getattr, hasattr=self.safe_hasattr,
                    setattr=self.safe_setattr, delattr=self.safe_delattr, ToolError=ToolError)
        return safe

    def guarded_import(self, name, globals=None, locals=None, fromlist=(), level=0):
        if level:
            raise ImportError("relative imports are not allowed in the sandbox")
        if not WorkerPolicy.import_allowed(name, self.allow):
            raise ImportError("import of '%s' is not allowed. Allowed imports: %s" % (name, ", ".join(self.allow)))
        module = __import__(name, None, None, fromlist, 0)
        for item in fromlist or ():
            if item == "*":
                continue
            if item.startswith("_"):
                raise ImportError("cannot import private name '%s' from '%s'" % (item, name))
            sub = getattr(module, item, None)
            if isinstance(sub, types.ModuleType) and not WorkerPolicy.import_allowed(sub.__name__, self.allow):
                raise ImportError("import of '%s' is not allowed" % sub.__name__)
        return ModuleProxy.wrap(module, self.allow)

    @staticmethod
    def _check_name(name):
        if not isinstance(name, str):
            raise TypeError("attribute name must be a string")
        if WorkerPolicy.is_forbidden_attr(name):
            raise SecurityViolation("access to attribute '%s' is not allowed in the sandbox" % name)

    def safe_getattr(self, obj, name, *default):
        self._check_name(name)
        return getattr(obj, name, *default)

    def safe_hasattr(self, obj, name):
        self._check_name(name)
        return hasattr(obj, name)

    def safe_setattr(self, obj, name, value):
        self._check_name(name)
        if isinstance(obj, types.ModuleType) or ModuleProxy.is_proxy(obj):
            raise SecurityViolation("modules are read-only in the sandbox")
        return setattr(obj, name, value)

    def safe_delattr(self, obj, name):
        self._check_name(name)
        return delattr(obj, name)
