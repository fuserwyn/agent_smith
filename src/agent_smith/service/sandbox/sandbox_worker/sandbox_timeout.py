class SandboxTimeout(BaseException):
    """Raised by SIGALRM; BaseException so user ``except Exception`` cannot swallow it."""
