"""HTTP transport failure without an HTTP status."""


class TransportError(Exception):
    """The request could not be completed (no HTTP status)."""
