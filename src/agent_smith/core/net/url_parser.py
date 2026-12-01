"""URL handling on the standard library only: split, host, %-decoding and query strings."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from agent_smith.core.net.split_url import SplitURL


class UrlParser:
    URL_RE = re.compile(r"^(?:(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*):)?(?://(?P<netloc>[^/?#]*))?(?P<path>[^?#]*)"
                        r"(?:\?(?P<query>[^#]*))?(?:#.*)?$")
    HEX_PAIR = re.compile(r"[0-9A-Fa-f]{2}")

    @classmethod
    def split(cls, url: str) -> SplitURL:
        """'https://user@host:8443/v1/x?a=1' -> SplitURL('https', 'host', 8443, '/v1/x', 'a=1').

        Also accepts a bare path ('/api/trace?path=x'), as received by an HTTP server."""
        m = cls.URL_RE.match(url.strip())
        if not m:
            raise ValueError(f"not a URL: {url!r}")
        scheme = (m.group("scheme") or "").lower()
        host, port = cls._host_port((m.group("netloc") or "").rsplit("@", 1)[-1])
        path = m.group("path") or "/"
        return SplitURL(scheme, host.lower(), port, path if path.startswith("/") else "/" + path, m.group("query") or "")

    @staticmethod
    def _host_port(netloc: str) -> Tuple[str, Optional[int]]:
        if netloc.startswith("["):                      # IPv6 literal: [::1]:8080
            end = netloc.find("]")
            host, rest = netloc[1:end], netloc[end + 1:]
            return host, int(rest[1:]) if rest.startswith(":") and rest[1:].isdigit() else None
        if ":" in netloc:
            name, _, num = netloc.rpartition(":")
            if num.isdigit():
                return name, int(num)
        return netloc, None

    @classmethod
    def hostname_of(cls, url: str) -> str:
        """Lower-case host of a URL ('' when there is none)."""
        try:
            return cls.split(url).host
        except ValueError:
            return ""

    @classmethod
    def unquote(cls, text: str, plus_is_space: bool = True) -> str:
        """Decode %XX escapes (UTF-8) and, in query strings, '+' as a space."""
        if plus_is_space:
            text = text.replace("+", " ")
        if "%" not in text:
            return text
        out, buf, i = [], bytearray(), 0
        while i < len(text):
            if text[i] == "%" and cls.HEX_PAIR.fullmatch(text[i + 1:i + 3]):
                buf.append(int(text[i + 1:i + 3], 16))
                i += 3
                continue
            if buf:
                out.append(buf.decode("utf-8", "replace"))
                buf = bytearray()
            out.append(text[i])
            i += 1
        if buf:
            out.append(buf.decode("utf-8", "replace"))
        return "".join(out)

    @classmethod
    def query_params(cls, query: str) -> Dict[str, List[str]]:
        """'a=1&b=x%20y&a=2' -> {'a': ['1', '2'], 'b': ['x y']} (blank values dropped, like the usual parsers)."""
        params: Dict[str, List[str]] = {}
        for part in query.split("&"):
            key, _, value = part.partition("=")
            if part and value:
                params.setdefault(cls.unquote(key), []).append(cls.unquote(value))
        return params
