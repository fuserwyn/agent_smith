"""Invalid UI action."""


class ActionError(ValueError):
    """Invalid action or parameters (reported to the UI as HTTP 400)."""
