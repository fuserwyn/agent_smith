"""A model entry of config/models.json."""

from __future__ import annotations

from typing import Any, Dict

from pydantic import BaseModel, Field


class ModelSpec(BaseModel):
    provider: str
    model: str
    notes: str = ""
    paid: bool = Field(default=False, description="Costs money (purchased credits); every model listed here is free")
    extra_body: Dict[str, Any] = Field(default_factory=dict,
                                       description="Merged over the provider's extra_body for this model only")
