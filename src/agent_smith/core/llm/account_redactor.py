"""Mask account identifiers in provider error bodies."""

from __future__ import annotations

import re


class AccountRedactor:
    """Provider error bodies can carry account identifiers (OpenRouter: "user_id":"user_..."); error texts end up
    in solution.json files that are committed, so the identifiers are masked before they are stored anywhere."""

    ACCOUNT_ID_RE = re.compile(r'("(?:user_id|organization_id|org_id|account_id)"\s*:\s*")[^"]*(")')
    INLINE_ID_RE = re.compile(r"\b(org|user|acct|proj)_[A-Za-z0-9]{8,}")  # Groq writes "organization `org_01…`"

    @classmethod
    def redact(cls, text: str) -> str:
        return cls.INLINE_ID_RE.sub(r"\1_<redacted>", cls.ACCOUNT_ID_RE.sub(r"\1<redacted>\2", text))
