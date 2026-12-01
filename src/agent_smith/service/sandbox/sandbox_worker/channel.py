"""Protocol channel (private fds, never reachable from user code)."""

import json
import os
import signal


class Channel:
    def __init__(self):
        # Duplicate the real stdin/stdout, then point fd 0/1 at /dev/null so
        # sandboxed code can neither read commands nor forge protocol messages.
        self._in = os.fdopen(os.dup(0), "r", encoding="utf-8", newline="\n")
        self._out = os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n")
        devnull = os.open(os.devnull, os.O_RDWR)
        os.dup2(devnull, 0)
        os.dup2(devnull, 1)
        os.close(devnull)

    def send(self, msg):
        # Block SIGALRM while writing so a timeout cannot corrupt a message.
        old = signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGALRM})
        try:
            self._out.write(json.dumps(msg) + "\n")
            self._out.flush()
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)

    def recv(self):
        line = self._in.readline()
        if not line:
            raise EOFError("host closed the channel")
        return json.loads(line)
