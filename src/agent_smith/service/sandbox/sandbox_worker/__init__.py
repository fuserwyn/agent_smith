"""Sandbox worker: executes untrusted Python code in a separate process.

This package is intentionally **self-contained and stdlib-only**: it is launched
as ``python -I -S sandbox_worker/__main__.py`` with an empty environment, so it must not import
anything from the project or from third-party packages (relative imports inside the package only).

Protocol (JSON lines over private file descriptors)::

    host -> worker : {"type": "init", "config": {...}, "tools": [...], "extras": [...]}
                     {"type": "exec", "code": "..."}
                     {"type": "tool_result", "ok": true, "result": "..."}
    worker -> host : {"type": "ready", "rss_kb": 12345}
                     {"type": "out", "data": "..."}            (streamed stdout)
                     {"type": "tool_call", "name": "...", "args": {...}}
                     {"type": "done", "status": "...", ...}

Security layers (defence in depth):
  1. AST policy       - rejects dunder/frame attribute access and forbidden imports
                        before anything runs (PolicyChecker).
  2. Restricted builtins - no eval/exec/compile/input/globals/...; safe getattr family;
                        guarded ``__import__`` with an allowlist (SafeBuiltins).
  3. Module proxies   - imported modules are wrapped so ``_private`` names and
                        non-allowlisted sub-modules (``random._os``, ``typing.sys``) are hidden (ModuleProxy).
  4. Audit hook       - ``sys.addaudithook`` (cannot be removed) blocks file access
                        outside ``allowed_directories``, sockets, subprocesses, ctypes... (AuditHook).
  5. OS limits        - SIGALRM timeout (paused during tool calls), RLIMIT_AS on Linux;
                        the host additionally hard-kills on timeout / RSS overflow.
"""
