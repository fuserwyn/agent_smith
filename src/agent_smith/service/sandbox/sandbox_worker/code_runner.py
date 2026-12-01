"""Run one code block: parse, policy-check, execute under the timer, report."""

import ast
import linecache
import signal
import traceback

from .final_answer_signal import FinalAnswerSignal
from .policy_checker import PolicyChecker
from .process_stats import ProcessStats
from .sandbox_timeout import SandboxTimeout
from .worker_policy import WorkerPolicy


class CodeRunner:
    FILENAME = WorkerPolicy.SANDBOX_FILENAME

    def __init__(self, worker):
        self.worker = worker

    def run(self, code):
        w = self.worker
        w.final.reset()
        w.stdout.reset()
        result = {"type": "done", "status": "ok", "error": None, "value": None}
        # Register source so tracebacks can show the offending line.
        linecache.cache[self.FILENAME] = (len(code), None, code.splitlines(True), self.FILENAME)
        tree = self._checked_tree(code, result)
        if tree is None:
            return result
        w.final.sources.append(code)
        self._execute(tree, result)
        if w.final.called:
            # final_answer wins even if user code caught the signal.
            result.update(final_answer=w.final.value,
                          status="final_answer" if result["status"] in ("ok",) else result["status"])
        result["truncated"] = w.stdout.truncated
        if w.tracer:
            result["trace"] = w.tracer.result()
        result["rss_kb"] = ProcessStats.current_rss_kb()
        return result

    def _checked_tree(self, code, result):
        try:
            tree = ast.parse(code, self.FILENAME, "exec")
        except SyntaxError as exc:
            result.update(status="syntax_error", error="SyntaxError: %s (line %s)\n    %s" % (
                exc.msg, exc.lineno, (exc.text or "").rstrip()))
            return None
        checker = PolicyChecker(self.worker.allowlist)
        checker.visit(tree)
        if checker.errors:
            result.update(status="security_error",
                          error="SecurityError: code rejected before execution:\n  " + "\n  ".join(checker.errors))
            return None
        return tree

    def _execute(self, tree, result):
        last_expr = None
        if tree.body and isinstance(tree.body[-1], ast.Expr):
            last_expr = ast.Expression(tree.body.pop().value)
        timeout = float(self.worker.config.get("max_execution_time_seconds", 30))
        try:
            self._timed(tree, last_expr, timeout, result)
        except FinalAnswerSignal:
            pass
        except SandboxTimeout:
            result.update(status="timeout", error="TimeoutError: execution exceeded %ss" % timeout)
        except SystemExit as exc:
            result.update(status="system_exit", error="SystemExit(%r)" % (exc.code,), exit_code=exc.code
                          if isinstance(exc.code, (int, str, type(None))) else str(exc.code))
        except KeyboardInterrupt:
            result.update(status="keyboard_interrupt", error="KeyboardInterrupt")
        except MemoryError:
            result.update(status="memory", error="MemoryError: memory limit of %s MB exceeded"
                          % self.worker.config.get("max_memory_mb"))
        except BaseException as exc:  # noqa: BLE001 - everything else (RecursionError too) is reported to the LLM
            result.update(status="error", error=self.format_exception(exc))
        finally:
            try:
                self.worker.stdout.flush()
            except Exception:
                pass

    def _timed(self, tree, last_expr, timeout, result):
        tracer, namespace = self.worker.tracer, self.worker.namespace
        signal.setitimer(signal.ITIMER_REAL, timeout)
        if tracer:
            tracer.start()
        try:
            exec(compile(tree, self.FILENAME, "exec"), namespace)
            if last_expr is not None:
                value = eval(compile(last_expr, self.FILENAME, "eval"), namespace)
                if value is not None:
                    result["value"] = repr(value)[:5000]
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            if tracer:
                tracer.stop()

    def format_exception(self, exc):
        frames = [f for f in traceback.extract_tb(exc.__traceback__) if f.filename == self.FILENAME]
        lines = []
        if frames:
            lines.append("Traceback (most recent call last):")
            for f in frames:
                lines.append("  Line %s, in %s" % (f.lineno, f.name))
                if f.line:
                    lines.append("    " + f.line.strip())
        lines.extend(traceback.format_exception_only(type(exc), exc))
        return "\n".join(line.rstrip("\n") for line in lines)
