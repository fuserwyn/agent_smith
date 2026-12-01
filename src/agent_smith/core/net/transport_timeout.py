"""HTTP connect or read timeout."""

from agent_smith.core.net.transport_error import TransportError


class TransportTimeout(TransportError):
    """Connecting or reading took longer than the timeout."""
