"""The program that runs an MBPP candidate against its assert-style tests."""

from __future__ import annotations

import ast
import json
from typing import List, Optional


class MbppTestHarness:
    @staticmethod
    def build(code: str, tests: List[str], test_imports: Optional[List[str]]) -> str:
        """Candidate code + test imports + one try/except block per assert."""
        harness = code.rstrip() + "\n\n" + "\n".join(test_imports or []) + "\n"
        return harness + "\n".join(MbppTestHarness.block(i + 1, t) for i, t in enumerate(tests))

    @classmethod
    def block(cls, index: int, test: str) -> str:
        """Turn ``assert f(x) == y`` into code that reports PASS/FAIL with the actual value."""
        label = json.dumps(test.strip())
        body = cls._compare_body(index, test, label) or f"    {test.strip()}\n    print('PASS {index}: ' + {label})\n"
        return (f"try:\n{body}except AssertionError:\n    print('FAIL {index}: ' + {label})\n"
                f"except Exception as _e:\n    print('ERROR {index}: ' + {label} + '\\n    ' + "
                f"type(_e).__name__ + ': ' + str(_e)[:300])\n")

    @staticmethod
    def _compare_body(index: int, test: str, label: str) -> Optional[str]:
        try:
            node = ast.parse(test.strip()).body[0]
        except (SyntaxError, IndexError):
            return None
        if not (isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare) and len(node.test.ops) == 1
                and isinstance(node.test.ops[0], ast.Eq)):
            return None
        left, right = ast.unparse(node.test.left), ast.unparse(node.test.comparators[0])
        return (f"    _got = {left}\n    _exp = {right}\n"
                f"    if _got == _exp:\n        print('PASS {index}: ' + {label})\n"
                f"    else:\n        print('FAIL {index}: ' + {label} + '\\n    got:      ' + repr(_got)[:300]"
                f" + '\\n    expected: ' + repr(_exp)[:300])\n")
