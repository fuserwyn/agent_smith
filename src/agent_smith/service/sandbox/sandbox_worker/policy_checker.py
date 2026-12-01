"""Static checks run on the AST before execution."""

import ast

from .worker_policy import WorkerPolicy


class PolicyChecker(ast.NodeVisitor):
    """Static checks run on the AST before execution."""

    def __init__(self, allowlist):
        self.allowlist = allowlist
        self.errors = []

    def _err(self, node, msg):
        self.errors.append("line %s: %s" % (getattr(node, "lineno", "?"), msg))

    def visit_Attribute(self, node):
        if WorkerPolicy.is_forbidden_attr(node.attr):
            self._err(node, "access to attribute '%s' is not allowed in the sandbox" % node.attr)
        self.generic_visit(node)

    def visit_Name(self, node):
        n = node.id
        if n.startswith("__") and n.endswith("__") and n not in WorkerPolicy.SAFE_DUNDER_NAMES:
            self._err(node, "use of name '%s' is not allowed in the sandbox" % n)
        self.generic_visit(node)

    def visit_Import(self, node):
        for alias in node.names:
            if not WorkerPolicy.import_allowed(alias.name, self.allowlist):
                self._err(node, "import of '%s' is not allowed (allowed: %s)"
                          % (alias.name, ", ".join(self.allowlist)))
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.level:
            self._err(node, "relative imports are not allowed")
        elif not WorkerPolicy.import_allowed(node.module or "", self.allowlist):
            self._err(node, "import from '%s' is not allowed (allowed: %s)"
                      % (node.module, ", ".join(self.allowlist)))
        self.generic_visit(node)
