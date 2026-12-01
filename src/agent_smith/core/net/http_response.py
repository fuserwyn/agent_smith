"""An HTTP response: status, case-insensitive headers, text and json()."""

from __future__ import annotations

import json
from typing import Any, Dict, Optional


class HttpResponse:
    def __init__(self, status_code: int, text: str = "", headers: Optional[Dict[str, str]] = None):
        self.status_code = status_code
        self.text = text
        self.headers: Dict[str, str] = {k.lower(): v for k, v in (headers or {}).items()}

    def header(self, name: str, default: Optional[str] = None) -> Optional[str]:
        return self.headers.get(name.lower(), default)

    def json(self) -> Any:
        return json.loads(self.text)  # ValueError (JSONDecodeError) on a non-JSON body
