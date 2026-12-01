"""Replacement for sys.stdout/sys.stderr: streams user output to the host."""

import io


class StreamingStdout(io.TextIOBase):
    """Replacement for sys.stdout/sys.stderr: streams user output to the host."""

    def __init__(self, channel, limit):
        self.channel = channel
        self.limit = limit
        self.sent = 0
        self.truncated = False
        self.buffer_ = ""

    def writable(self):
        return True

    def write(self, s):
        if not isinstance(s, str):
            raise TypeError("write() argument must be str")
        if self.sent >= self.limit:
            self.truncated = True
            return len(s)
        room = self.limit - self.sent
        if len(s) > room:
            s, self.truncated = s[:room], True
        self.sent += len(s)
        self.buffer_ += s
        if "\n" in self.buffer_ or len(self.buffer_) > 4096:
            self.flush()
        return len(s)

    def flush(self):
        if self.buffer_:
            data, self.buffer_ = self.buffer_, ""
            self.channel.send({"type": "out", "data": data})

    def reset(self):
        self.flush()
        self.sent = 0
        self.truncated = False
