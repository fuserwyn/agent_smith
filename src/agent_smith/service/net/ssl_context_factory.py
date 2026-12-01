"""TLS context verified against the certifi CA bundle when present."""

from __future__ import annotations

import ssl


class SslContextFactory:
    @staticmethod
    def create() -> ssl.SSLContext:
        """certifi when installed (the Python builds of uv on macOS may not find the OS certificates)."""
        try:
            import certifi  # CA bundle; present with every Python HTTP stack, declared in pyproject
            return ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            return ssl.create_default_context()
