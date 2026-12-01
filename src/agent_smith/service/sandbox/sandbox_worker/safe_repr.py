"""repr() that never runs user code: only builtin values are rendered in full."""

import types


class SafeRepr:
    PLAIN = (int, float, complex, bool, str, bytes, type(None))
    BRACKETS = {list: "[%s]", tuple: "(%s)", set: "{%s}", frozenset: "frozenset({%s})"}

    @classmethod
    def of(cls, value, depth=0, limit=100):
        t = type(value)
        if t in cls.PLAIN:
            text = repr(value)
        elif t in cls.BRACKETS and depth < 2:
            text = cls._sequence(value, t, depth)
        elif t is dict and depth < 2:
            pairs = list(value.items())[:6]
            text = "{" + ", ".join("%s: %s" % (cls.of(k, depth + 1, 30), cls.of(v, depth + 1, 40))
                                   for k, v in pairs) + (", ..." if len(value) > 6 else "") + "}"
        elif isinstance(value, types.FunctionType):
            text = "<function %s>" % value.__name__
        elif isinstance(value, type):
            text = "<class %s>" % value.__name__
        else:
            text = "<%s object>" % t.__name__
        return text if len(text) <= limit else text[: limit - 3] + "..."

    @classmethod
    def _sequence(cls, value, t, depth):
        if t in (list, tuple):
            inner = ", ".join(cls.of(v, depth + 1, 40) for v in list(value)[:8])
        else:
            inner = ", ".join(sorted(cls.of(v, depth + 1) for v in list(value)[:8]))
        if len(value) > 8:
            inner += ", ..."
        return cls.BRACKETS[t] % inner
