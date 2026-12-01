"""Minimal HTTP for the LLM client, on the standard library only (``http.client`` + ``ssl``).

The agent needs exactly one kind of request, a JSON POST to an OpenAI-compatible ``/chat/completions`` endpoint, so
a third-party HTTP client is not needed. TLS is verified against the ``certifi`` CA bundle when it is installed,
proxy variables are honoured. Errors: ``TransportTimeout`` (connect or read timeout) and ``TransportError`` (DNS,
refused connection, TLS, broken response); the LLM client turns both into retryable ``LLMError``.
"""

from __future__ import annotations

import http.client
import socket
import ssl
from typing import Dict, Optional, Tuple

from agent_smith.core.net.http_response import HttpResponse
from agent_smith.core.net.split_url import SplitURL
from agent_smith.core.net.transport_error import TransportError
from agent_smith.core.net.transport_timeout import TransportTimeout
from agent_smith.core.net.url_parser import UrlParser
from agent_smith.service.net.proxy_resolver import ProxyResolver
from agent_smith.service.net.ssl_context_factory import SslContextFactory


class HttpTransport:
    """One connection per request (an agent step is seconds of LLM time: the TLS handshake does not matter).

    A transport takes (method, url, body, headers, timeout, connect_timeout) and returns an HttpResponse."""

    def __init__(self) -> None:
        self._ctx: Optional[ssl.SSLContext] = None

    def __call__(self, method: str, url: str, body: bytes, headers: Dict[str, str], timeout: float,
                 connect_timeout: float) -> HttpResponse:
        target = UrlParser.split(url)
        if target.scheme not in ("http", "https") or not target.host:
            raise TransportError(f"unsupported URL: {url}")
        try:
            conn, path = self._connection(target, url, connect_timeout)
            try:
                return self._exchange(conn, method, path, body, headers, timeout)
            finally:
                conn.close()
        except (socket.timeout, TimeoutError) as exc:
            raise TransportTimeout(str(exc) or "timed out") from exc
        except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
            raise TransportError(str(exc) or exc.__class__.__name__) from exc

    def _connection(self, target: SplitURL, url: str, connect_timeout: float) -> Tuple[http.client.HTTPConnection, str]:
        https = target.scheme == "https"
        port = target.port or (443 if https else 80)
        proxy = ProxyResolver.proxy_for(target.scheme, target.host)
        if https and self._ctx is None:
            self._ctx = SslContextFactory.create()
        if proxy and https:     # CONNECT tunnel, TLS to the real host inside it
            conn = http.client.HTTPSConnection(proxy.host, proxy.port or 80, timeout=connect_timeout, context=self._ctx)
            conn.set_tunnel(target.host, port)
            return conn, target.target
        if proxy:               # plain HTTP through a proxy: absolute request target
            return http.client.HTTPConnection(proxy.host, proxy.port or 80, timeout=connect_timeout), url
        if https:
            return http.client.HTTPSConnection(target.host, port, timeout=connect_timeout, context=self._ctx), target.target
        return http.client.HTTPConnection(target.host, port, timeout=connect_timeout), target.target

    @staticmethod
    def _exchange(conn: http.client.HTTPConnection, method: str, path: str, body: bytes, headers: Dict[str, str],
                  timeout: float) -> HttpResponse:
        conn.connect()
        if conn.sock is not None:
            conn.sock.settimeout(timeout)      # from now on: the read timeout
        conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        raw = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
        return HttpResponse(resp.status, raw.decode(charset, "replace"), dict(resp.getheaders()))
