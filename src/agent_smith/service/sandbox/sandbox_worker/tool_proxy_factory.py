"""Python functions in the sandbox namespace that forward tool calls to the host."""

import json
import signal

from .safe_repr import SafeRepr
from .tool_error import ToolError


class ToolProxyFactory:
    def __init__(self, worker):
        self.worker = worker

    def make(self, name, params, doc):
        factory = self
        names = [p["name"] for p in params]
        required = [p["name"] for p in params if p.get("required")]

        def tool(*args, **kwargs):
            call = factory.bind(name, names, required, args, kwargs)
            written = "%s(%s)" % (name.lstrip("_"), ", ".join(
                [SafeRepr.of(a, 0, 300) for a in args] + ["%s=%s" % (k, SafeRepr.of(v, 0, 300)) for k, v in kwargs.items()]))
            return factory.call_host_tool(name, call, written)

        tool.__name__ = name.lstrip("_")
        tool.__doc__ = doc
        return tool

    @staticmethod
    def bind(name, names, required, args, kwargs):
        """Arguments by parameter name, with the errors Python itself would raise."""
        if len(args) > len(names):
            raise TypeError("%s() takes at most %d positional arguments (%d given)" % (name, len(names), len(args)))
        call = dict(zip(names, args))
        for k, v in kwargs.items():
            if k in call:
                raise TypeError("%s() got multiple values for argument '%s'" % (name, k))
            if names and k not in names:
                raise TypeError("%s() got an unexpected keyword argument '%s'. Parameters: %s"
                                % (name, k, ", ".join(names)))
            call[k] = v
        missing = [r for r in required if r not in call]
        if missing:
            raise TypeError("%s() missing required argument(s): %s" % (name, ", ".join(missing)))
        return call

    def call_host_tool(self, name, args, written=""):
        # Pause the sandbox timer: MCP work does not count toward the code timeout.
        remaining, _ = signal.setitimer(signal.ITIMER_REAL, 0)
        try:
            self.worker.stdout.flush()
            try:
                json.dumps(args)
            except TypeError as exc:
                raise TypeError("tool arguments must be JSON-serialisable: %s" % exc)
            tracer = self.worker.tracer
            line = tracer.last_line if tracer else 0
            self._trace(tracer, {"e": "tool", "l": line, "n": name.lstrip("_"),
                                 "a": {k: SafeRepr.of(v, 0, 80) for k, v in args.items()}})
            self.worker.channel.send({"type": "tool_call", "name": name, "args": args, "line": line, "written": written})
            reply = self.worker.channel.recv()
            text = reply.get("result") if reply.get("ok") else reply.get("error")
            self._trace(tracer, {"e": "tool_result", "l": line, "n": name.lstrip("_"), "ok": bool(reply.get("ok")),
                                 "r": SafeRepr.of(str(text or ""), 0, 160)})
        finally:
            if remaining > 0:
                signal.setitimer(signal.ITIMER_REAL, remaining)
        if reply.get("ok"):
            return reply.get("result")
        raise ToolError(reply.get("error", "tool failed"))

    @staticmethod
    def _trace(tracer, entry):
        if tracer and tracer.active:
            tracer.add(entry)
