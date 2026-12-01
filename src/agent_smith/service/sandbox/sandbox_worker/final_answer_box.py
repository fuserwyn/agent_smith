"""final_answer(): what was submitted, and the source of a submitted function."""

import ast

from .final_answer_signal import FinalAnswerSignal
from .safe_repr import SafeRepr


class FinalAnswerBox:
    def __init__(self, worker):
        self.worker = worker
        self.value = None
        self.called = False
        self.sources = []  # every executed code block, for final_answer(func)

    def reset(self):
        self.value = None
        self.called = False

    def function(self):
        box = self

        def final_answer(answer):
            """Submit the final answer and stop the agent loop."""
            if callable(answer) and not isinstance(answer, str):
                answer = box.source_of(getattr(answer, "__name__", "")) or str(answer)
            box.value = answer if isinstance(answer, str) else str(answer)
            box.called = True
            tracer = box.worker.tracer
            if tracer and tracer.active:
                tracer.add({"e": "final", "l": tracer.last_line, "r": SafeRepr.of(box.value, 0, 160)})
            raise FinalAnswerSignal()

        return final_answer

    def source_of(self, name):
        """Recover ``def name(...)`` source (plus module-level imports) from executed code."""
        for src in reversed(self.sources):
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            imports = [ast.get_source_segment(src, n) for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name:
                    seg = ast.get_source_segment(src, node)
                    return "\n".join([i for i in imports if i] + [seg])
        return None
