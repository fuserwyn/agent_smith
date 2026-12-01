"""Execution tracer (line-by-line path of sandboxed code, for the UI)."""

from .final_answer_signal import FinalAnswerSignal
from .module_proxy import ModuleProxy
from .safe_repr import SafeRepr
from .worker_policy import WorkerPolicy


class ExecutionTracer:
    """Records which lines of ``<sandbox>`` code run, in order, with variable changes.

    Installed with ``sys.settrace`` during setup (before the audit hook forbids it)
    and active only while sandboxed code executes. Entries (compact keys)::

        {"e": "call"|"line"|"return"|"exception"|"tool"|"tool_result"|"final",
         "l": line, "f": function, "d": depth, "v": {name: repr} (changed variables), ...}
    """

    MAX_ENTRIES = 600

    def __init__(self, hidden_names):
        self.hidden = hidden_names
        self.active = False
        self.entries = []
        self.dropped = 0
        self.snapshots = {}
        self.last_index = {}
        self.depth = 0
        self.last_line = 0

    def start(self):
        # The module snapshot ("<module>") persists across executions: variables carry over.
        module_snapshot = self.snapshots.get("<module>", {})
        self.entries, self.dropped, self.depth, self.last_line = [], 0, 0, 0
        self.snapshots, self.last_index = {"<module>": module_snapshot}, {}
        self.active = True

    def stop(self):
        self.active = False

    def add(self, entry):
        if len(self.entries) >= self.MAX_ENTRIES:
            self.dropped += 1
            return None
        self.entries.append(entry)
        return len(self.entries) - 1

    @staticmethod
    def _key(frame):
        return "<module>" if frame.f_code.co_name == "<module>" else id(frame)

    def _vars(self, frame):
        scope = frame.f_globals if frame.f_code.co_name == "<module>" else frame.f_locals
        out = {}
        for name, value in list(scope.items())[:60]:
            if name.startswith("_") or name in self.hidden or ModuleProxy.is_proxy(value):
                continue
            out[name] = SafeRepr.of(value)
        return out

    def _attribute_changes(self, frame):
        """Variables changed since the previous event of this frame are the effect of that
        frame's previous line: attach them to that entry."""
        key = self._key(frame)
        now = self._vars(frame)
        before = self.snapshots.get(key, {})
        self.snapshots[key] = now
        changes = {k: v for k, v in now.items() if before.get(k) != v}
        idx = self.last_index.get(key)
        if changes and idx is not None and idx < len(self.entries):
            self.entries[idx].setdefault("v", {}).update(changes)
            return {}
        return changes

    def global_trace(self, frame, event, arg):
        if not self.active or frame.f_code.co_filename != WorkerPolicy.SANDBOX_FILENAME:
            return None
        if event == "call" and frame.f_code.co_name != "<module>":
            self.depth += 1
            key = self._key(frame)
            self.snapshots[key] = self._vars(frame)
            idx = self.add({"e": "call", "l": frame.f_lineno, "f": frame.f_code.co_name, "d": self.depth,
                            "v": dict(self.snapshots[key])})
            self.last_index[key] = idx
        return self.local_trace

    def local_trace(self, frame, event, arg):
        if not self.active:
            return None
        name, key = frame.f_code.co_name, self._key(frame)
        if event == "line":
            self._attribute_changes(frame)
            self.last_line = frame.f_lineno
            self.last_index[key] = self.add({"e": "line", "l": frame.f_lineno, "f": name, "d": self.depth})
        elif event == "return":
            self._on_return(frame, name, key, arg)
        elif event == "exception":
            exc_type = arg[0] if arg else None
            if exc_type is not FinalAnswerSignal:
                self.add({"e": "exception", "l": frame.f_lineno, "f": name, "d": self.depth,
                          "x": getattr(exc_type, "__name__", "Exception")})
        return self.local_trace

    def _on_return(self, frame, name, key, arg):
        self._attribute_changes(frame)
        if name != "<module>":
            self.add({"e": "return", "l": frame.f_lineno, "f": name, "d": self.depth, "r": SafeRepr.of(arg)})
            self.depth = max(0, self.depth - 1)
            self.snapshots.pop(key, None)
            self.last_index.pop(key, None)

    def result(self):
        return {"entries": self.entries, "dropped": self.dropped}
