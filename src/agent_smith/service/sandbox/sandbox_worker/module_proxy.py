"""Read-only views of imported modules for sandboxed code."""

import types

from .worker_policy import WorkerPolicy


class ModuleProxy:
    @classmethod
    def wrap(cls, module, allowlist):
        """Return a read-only view of ``module`` hiding private names and forbidden sub-modules.

        The real module lives only in the closures below: it is not reachable through any attribute of the
        proxy (closures are behind dunder attributes, which the AST policy and the safe ``getattr`` both reject).
        The proxy type is created with ``type()`` so that each module gets its own closed-over view.
        """
        mod_name = module.__name__

        def public_names():
            names = getattr(module, "__all__", None) or [n for n in dir(module) if not n.startswith("_")]
            return [n for n in names if not (isinstance(getattr(module, n, None), types.ModuleType)
                                             and not WorkerPolicy.import_allowed(getattr(module, n).__name__, allowlist))]

        def get(self, name):
            if name == "__all__":
                return public_names()
            if name.startswith("_") and name not in ("__name__", "__doc__"):
                raise AttributeError("access to private attribute '%s.%s' is not allowed" % (mod_name, name))
            return cls._public_value(module, mod_name, name, allowlist)

        def read_only(self, *args):
            raise AttributeError("sandboxed modules are read-only")

        proxy_type = type("module", (), {
            "__slots__": (), "__module__": __name__, "__getattr__": get, "__setattr__": read_only,
            "__delattr__": read_only, "__dir__": lambda self: public_names(),
            "__repr__": lambda self: "<sandboxed module '%s'>" % mod_name})
        return proxy_type()

    @classmethod
    def _public_value(cls, module, mod_name, name, allowlist):
        value = getattr(module, name)
        if isinstance(value, types.ModuleType):
            if not WorkerPolicy.import_allowed(value.__name__, allowlist):
                raise AttributeError("access to module '%s' via '%s.%s' is not allowed"
                                     % (value.__name__, mod_name, name))
            return cls.wrap(value, allowlist)
        return value

    @staticmethod
    def is_proxy(obj):
        return type(obj).__name__ == "module" and type(obj).__module__ == __name__
