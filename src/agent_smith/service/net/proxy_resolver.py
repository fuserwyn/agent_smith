"""HTTPS_PROXY / HTTP_PROXY / NO_PROXY; loopback never goes through a proxy."""

from __future__ import annotations

import os
from typing import Optional

from agent_smith.core.net.split_url import SplitURL
from agent_smith.core.net.url_parser import UrlParser


class ProxyResolver:
    LOOPBACK = {"localhost", "127.0.0.1", "::1"}

    @classmethod
    def proxy_for(cls, scheme: str, host: str) -> Optional[SplitURL]:
        if host in cls.LOOPBACK or cls._bypassed(host):
            return None
        name = "HTTPS_PROXY" if scheme == "https" else "HTTP_PROXY"
        value = os.environ.get(name) or os.environ.get(name.lower())
        return UrlParser.split(value if "://" in value else "http://" + value) if value else None

    @staticmethod
    def _bypassed(host: str) -> bool:
        no_proxy = os.environ.get("NO_PROXY") or os.environ.get("no_proxy") or ""
        for entry in (e.strip().lower().lstrip(".") for e in no_proxy.split(",")):
            if entry == "*" or (entry and (host == entry or host.endswith("." + entry))):
                return True
        return False
