"""A provider entry of config/models.json."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ProviderSpec(BaseModel):
    """A provider entry from ``config/models.json``."""

    name: str
    base_url: str
    key_env: Optional[str] = Field(
        default=None, description="Env-var prefix holding keys, e.g. OPENROUTER_API_KEY (None = keyless)"
    )
    hosts: List[str] = Field(default_factory=list, description="Hostnames that identify this provider")
    extra_headers: Dict[str, str] = Field(default_factory=dict)
    extra_body: Dict[str, Any] = Field(
        default_factory=dict, description="Extra JSON fields sent with every request (e.g. reasoning off)")
    limits: str = Field(default="", description="Free tier: what the provider caps (shown next to its free models)")
