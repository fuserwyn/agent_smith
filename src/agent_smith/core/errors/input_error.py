"""Bad CLI input."""


class InputError(Exception):
    """Bad input (task file, model choice, keys): reported in ``error`` with one line, no traceback."""
