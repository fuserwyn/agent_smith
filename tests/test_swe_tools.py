"""The mandatory tools tested independently (local executor on a temporary git repo)."""

import re

from agent_smith.service.tools.local_executor import LocalExecutor
from agent_smith.service.tools.swe_tools import SWEBenchTools


def tools(repo, script=None):
    return SWEBenchTools(LocalExecutor(str(repo)), eval_script=script)


def test_read_file_format_and_ranges(git_repo):
    t = tools(git_repo)
    out = t.read_file("pkg/mathutil.py", 1, 2)
    assert out == "1: def add(a, b):\n2:     return a - b"
    assert t.read_file(str(git_repo / "pkg/mathutil.py"), 9).startswith("9: ")
    assert "Error" in t.read_file("nope.py")


def test_search_code_format(git_repo):
    out = tools(git_repo).search_code("return a - b", "*.py")
    assert re.fullmatch(r"/.*/pkg/mathutil\.py:2     return a - b", out)


def test_definition_and_references(git_repo):
    t = tools(git_repo)
    assert t.search_function_or_class_definition_in_code("Calculator").endswith("mathutil.py:5 class Calculator:")
    refs = t.find_references("add", "pkg/mathutil.py", 1)
    assert refs.count("\n") >= 2 and refs.splitlines()[0].split(":")[0].endswith("mathutil.py")


def test_list_files(git_repo):
    out = tools(git_repo).list_files(".", "*.py")
    assert "mathutil.py" in out and ".git" not in out


def test_edit_file_unique_missing_ambiguous_and_syntax(git_repo):
    t = tools(git_repo)
    assert "not found" in t.edit_file("pkg/mathutil.py", "return a * b", "x")
    assert "occurs" in t.edit_file("pkg/mathutil.py", "    ", "  ")
    bad = t.edit_file("pkg/mathutil.py", "    return a - b", "    return (a + b")
    assert "NOT applied" in bad and "SyntaxError" in bad
    ok = t.edit_file("pkg/mathutil.py", "    return a - b", "    return a + b")
    assert ok.startswith("Edited") and "return a + b" in (git_repo / "pkg/mathutil.py").read_text()


def test_patch_run_command_and_run_tests(git_repo):
    t = tools(git_repo, script="cd {} && python -m pytest -q tests 2>&1; echo done".format(git_repo))
    assert "failed" in t.run_tests().lower()
    t.edit_file("pkg/mathutil.py", "return a - b", "return a + b")
    patch = t.get_patch()
    assert patch.startswith("diff --git") and "+    return a + b" in patch
    out = t.run_command("echo hi; echo err >&2; exit 3")
    assert "exit_code: 3" in out and "hi" in out and "err" in out
    assert "1 passed" in t.run_tests()


def test_search_code_falls_back_to_literal_text(git_repo):
    out = tools(git_repo).search_code("def add(a, b):", "*.py")  # ( ) are regex groups: no regex match
    assert "literal-text matches" in out and "mathutil.py:1 def add(a, b):" in out


def test_summarize_sympy_django_pytest_formats():
    from agent_smith.core.tools.test_output_summary import TestOutputSummary
    summ = TestOutputSummary.summarize
    sympy = "test_Vector ok\ntest_Vector_diffs E\ntest_vector_var_in_dcm E\n= tests finished: 1 passed, 3 exceptions, in 0.66 seconds ="
    assert summ(sympy).startswith("summary: 1 passed, 3 failed/errored") and "test_Vector_diffs E" in summ(sympy)
    django = "test_a (m.T) ... ok\ntest_b (m.T) ... FAIL\nRan 2 tests in 0.1s\nFAILED (failures=1)"
    assert summ(django).startswith("summary: 1 passed, 1 failed/errored")
    pytest_out = "PASSED t.py::a\nFAILED t.py::b - assert 0\n==== 1 failed, 1 passed in 0.1s ===="
    assert summ(pytest_out).startswith("summary: 1 passed, 1 failed/errored")


def test_run_tests_keeps_stdout_stderr_order(git_repo):
    script = "echo noise >&2\nset -x\n: '>>>>> Start Test Output'\necho 'test_add ok'\n: '>>>>> End Test Output'\necho late >&2\n"
    out = tools(git_repo, script=script).run_tests()
    assert "summary: 1 passed, 0 failed" in out and "late" not in out
