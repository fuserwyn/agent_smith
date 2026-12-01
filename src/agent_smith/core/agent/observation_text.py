"""Texts the loop sends back to the model as (parts of) observations."""

from __future__ import annotations

import re


class ObservationText:
    LOCATION_RE = re.compile(r"(/[\w./-]+\.py):(\d+)")
    CUT_OFF = ("Your reply was cut off at the output limit ({tokens} tokens), so its code was incomplete. Write long "
               "content in several smaller steps (e.g. the first part of a file, then the rest in the next steps).")
    REPEATED = ("[WARNING] You already executed exactly this code at step {step} and got the same result. Repeating "
                "it will not help: use what you learned (e.g. read_file on a file you found, or edit it) and do "
                "something different.")

    @staticmethod
    def truncate(text: str, limit: int) -> str:
        if len(text) <= limit:
            return text
        head, tail = int(limit * 0.4), int(limit * 0.6)
        return (text[:head] + f"\n[... observation truncated: {len(text)} chars total, showing first {head} and "
                f"last {tail}. Print less or narrow your query ...]\n" + text[-tail:])

    @classmethod
    def navigation_hint(cls, previous_output: str) -> str:
        """Suggest the obvious next move after a repeated search: open the first location it found."""
        m = cls.LOCATION_RE.search(previous_output or "")
        if not m:
            return "Try a different search term, or read_file a file you already know."
        path, line = m.group(1), int(m.group(2))
        return f"You already found {path}:{line}. Next step: print(read_file({path!r}, {max(1, line - 20)}, {line + 60}))"

    @classmethod
    def loop_notice(cls, repeat_of: int, previous_output: str) -> str:
        return (f"[LOOP] This is exactly the code of step {repeat_of}; it was NOT executed "
                f"again (same result as before). {cls.navigation_hint(previous_output)}")
