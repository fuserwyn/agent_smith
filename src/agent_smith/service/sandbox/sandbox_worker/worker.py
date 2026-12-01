"""The worker process: set up the restricted environment, then serve exec requests."""

import os
import signal
import sys

from .audit_hook import AuditHook
from .channel import Channel
from .code_runner import CodeRunner
from .execution_tracer import ExecutionTracer
from .final_answer_box import FinalAnswerBox
from .namespace_builder import NamespaceBuilder
from .process_stats import ProcessStats
from .sandbox_timeout import SandboxTimeout
from .streaming_stdout import StreamingStdout


class Worker:
    def __init__(self):
        self.channel = Channel()
        self.config = {}
        self.allowlist = []
        self.namespace = {}
        self.final = FinalAnswerBox(self)
        self.stdout = None
        self.tracer = None
        self.runner = CodeRunner(self)

    def setup(self, init):
        self.config = init["config"]
        self.allowlist = list(self.config.get("authorized_imports", []))
        allowed_dirs = [os.path.realpath(d) for d in self.config.get("allowed_directories", [])]
        # The stdlib may be *read* (lazy imports inside allowed modules need it).
        read_only_dirs = [os.path.realpath(os.path.dirname(os.__file__))]
        self._enter_work_dir(allowed_dirs)
        self._preimport()
        ProcessStats.apply_memory_limit(int(self.config.get("max_memory_mb", 512)))
        self.stdout = StreamingStdout(self.channel, int(self.config.get("max_output_chars", 20000)))
        sys.stdout = self.stdout
        sys.stderr = self.stdout
        self.namespace = NamespaceBuilder(self).build(init.get("tools", []), init.get("extras", []))
        signal.signal(signal.SIGALRM, self._on_alarm)
        if init.get("trace"):
            # Must happen before the audit hook, which forbids sys.settrace afterwards.
            self.tracer = ExecutionTracer(set(self.namespace) | {"ToolError"})
            sys.settrace(self.tracer.global_trace)
        sys.addaudithook(AuditHook(allowed_dirs, read_only_dirs, self.allowlist))

    @staticmethod
    def _enter_work_dir(allowed_dirs):
        """Work in the first existing allowed directory (or the scratch dir if creatable)."""
        for d in allowed_dirs:
            try:
                os.makedirs(d, exist_ok=True)
            except OSError:
                continue
            if os.path.isdir(d):
                os.chdir(d)
                return

    def _preimport(self):
        """Pre-import allowlisted modules before the audit hook locks the filesystem."""
        for entry in self.allowlist:
            try:
                __import__(entry[:-2] if entry.endswith(".*") else entry)
            except Exception:
                pass

    @staticmethod
    def _on_alarm(signum, frame):
        raise SandboxTimeout()

    def loop(self):
        self.setup(self.channel.recv())
        self.channel.send({"type": "ready", "rss_kb": ProcessStats.current_rss_kb()})
        while True:
            try:
                msg = self.channel.recv()
            except EOFError:
                return
            if msg.get("type") == "exec":
                self.channel.send(self.runner.run(msg.get("code", "")))
            elif msg.get("type") == "shutdown":
                return

    @classmethod
    def main(cls):
        # Ctrl+C is delivered to the host only (the host starts us in a new session too).
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        cls().loop()
